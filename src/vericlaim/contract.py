"""Contract clauses: parsing, lexical retrieval, and the coverage reasoner.

Clause *applicability* is decided by explicit rules (auditable, deterministic). The lexical
retriever (TF-IDF cosine, no dependency) is used for incident types the rules do not know:
if no clause is a convincing match the reasoner answers `undetermined` instead of guessing.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .schemas import Evidence, EvidenceStore
from .validation import parse_iso

_CLAUSE_RE = re.compile(r"^#{1,3}\s*Clause\s+(C-\d+)\s*[-–]\s*(.+)$", re.MULTILINE)


@dataclass
class Clause:
    clause_id: str
    title: str
    text: str


def load_clauses(path: Path) -> dict[str, Clause]:
    md = path.read_text(encoding="utf-8")
    matches = list(_CLAUSE_RE.finditer(md))
    clauses: dict[str, Clause] = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md)
        clauses[m.group(1)] = Clause(m.group(1), m.group(2).strip(), md[m.end():end].strip())
    return clauses


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z]+", text.lower().replace("_", " ")) if len(t) > 2]


def retrieve(query: str, clauses: dict[str, Clause], k: int = 2) -> list[tuple[str, float]]:
    """TF-IDF cosine ranking of clauses for a query. Returns [(clause_id, score)]."""
    docs = {cid: Counter(_tokens(c.title + " " + c.text)) for cid, c in clauses.items()}
    df = Counter(t for d in docs.values() for t in d)
    n = len(docs)
    idf = {t: math.log((n + 1) / (df[t] + 0.5)) + 1 for t in df}

    def vec(counter: Counter) -> dict[str, float]:
        return {t: c * idf.get(t, 0.0) for t, c in counter.items()}

    qv = vec(Counter(_tokens(query)))
    qn = math.sqrt(sum(v * v for v in qv.values())) or 1.0
    scored = []
    for cid, d in docs.items():
        dv = vec(d)
        dn = math.sqrt(sum(v * v for v in dv.values())) or 1.0
        scored.append((cid, sum(qv[t] * dv.get(t, 0.0) for t in qv) / (qn * dn)))
    return sorted(scored, key=lambda x: -x[1])[:k]


# --------------------------------------------------------------------- reasoner
COVERAGE_BY_TYPE = {"collision": "collision_damage"}
EXCLUDED_TYPES = {"mechanical_failure": "C-02"}
RETRIEVAL_MIN_SCORE = 0.25


def _add_clause(store: EvidenceStore, clauses: dict[str, Clause], cid: str) -> None:
    if cid in clauses and not store.has(cid):
        c = clauses[cid]
        store.add(Evidence(evidence_id=cid, source="contract", field=c.title, value=c.text, raw_ref=cid))


def contract_reasoner(store: EvidenceStore, clauses: dict[str, Clause]) -> None:
    """Write ev-coverage-verdict (+ cited clauses) into the store. Reads only the store."""
    itype = store.value("ev-form-incident-type")
    date_s = store.value("ev-form-incident-date")
    cov = store.value("ev-policy-coverage")
    if itype is None or cov is None:
        return  # invalid_input already recorded; the arbiter will route to a human

    # Clause C-03: evidence requirement (needs a damage photo OR a repair estimate, plus a description)
    has_evidence = store.has("ev-estimate-amount") or store.has("ev-image-present")
    has_estimate = store.has("ev-estimate-amount")
    if not store.value("ev-form-description") or not has_evidence or not has_estimate:
        _add_clause(store, clauses, "C-03")
        missing = []
        if not store.value("ev-form-description"):
            missing.append("incident description")
        if not has_estimate:
            missing.append("repair estimate")
        if not has_evidence:
            missing.append("damage evidence")
        store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                           value={"verdict": "undetermined", "clauses": ["C-03"],
                                  "reason": "missing evidence: " + ", ".join(missing)},
                           confidence=0.9))
        return

    if itype in EXCLUDED_TYPES:
        cid = EXCLUDED_TYPES[itype]
        _add_clause(store, clauses, cid)
        store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                           value={"verdict": "not_covered", "clauses": [cid],
                                  "reason": f"{itype} is excluded from collision_damage coverage"},
                           confidence=0.95))
        return

    needed = COVERAGE_BY_TYPE.get(itype)
    if needed is None:  # unknown type -> try retrieval, never guess
        ranked = retrieve(f"{itype} {store.value('ev-form-description', '')}", clauses, k=1)
        if ranked and ranked[0][1] >= RETRIEVAL_MIN_SCORE:
            _add_clause(store, clauses, ranked[0][0])
        store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                           value={"verdict": "undetermined", "clauses": [ranked[0][0]] if ranked and ranked[0][1] >= RETRIEVAL_MIN_SCORE else [],
                                  "reason": f"no deterministic rule for incident type '{itype}'"},
                           confidence=0.4))
        return

    _add_clause(store, clauses, "C-01")
    d, start, end = parse_iso(date_s), parse_iso(store.value("ev-policy-effective-from")), parse_iso(store.value("ev-policy-effective-to"))
    if d is None or start is None or end is None:
        store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                           value={"verdict": "undetermined", "clauses": ["C-01"], "reason": "unreadable dates"},
                           confidence=0.3))
        return
    if needed not in cov:
        store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                           value={"verdict": "not_covered", "clauses": ["C-01"],
                                  "reason": f"policy does not include {needed}"}, confidence=0.9))
        return
    if not (start <= d <= end):
        store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                           value={"verdict": "not_covered", "clauses": ["C-01"],
                                  "reason": f"incident {d} outside policy period {start}..{end}"},
                           confidence=0.95))
        return

    # Covered in principle: compute eligible amount (C-05). The verified document wins over the form.
    amount = store.value("ev-estimate-amount")
    deductible = float(store.value("ev-policy-deductible", 0))
    _add_clause(store, clauses, "C-05")
    eligible = max(0.0, float(amount) - deductible)
    store.add(Evidence(evidence_id="ev-eligible-amount", source="reasoner", field="eligible_amount_eur",
                       value=eligible, raw_ref="C-05"))
    store.add(Evidence(evidence_id="ev-coverage-verdict", source="reasoner", field="coverage_verdict",
                       value={"verdict": "covered", "clauses": ["C-01", "C-05"],
                              "reason": f"collision within policy period; estimate {amount:.0f} EUR minus deductible {deductible:.0f} EUR"},
                       confidence=0.9))
