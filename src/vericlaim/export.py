"""Export an EvidenceStore to the official contract (contracts/evidence-store.schema.json).

Internal evidence keeps rich typed values; the exported form adds a human-readable `claim` sentence per
evidence plus the `fraud` and `consistency` blocks required by the challenge contract.
"""
from __future__ import annotations

import re
from typing import Any

from .schemas import EvidenceStore

_SOURCE_TYPE = {"form": "form", "policy": "contract", "contract": "contract", "estimate": "pdf", "image": "image"}
_CONTRADICTION_SIGNALS = {"amount_mismatch_strong", "estimate_before_incident", "photo_vs_narrative", "severity_vs_estimate"}


def _ev_id(raw: str) -> str:
    s = re.sub(r"[^a-z0-9-]", "-", raw.lower())
    return s if s.startswith("ev-") else "ev-contract-" + s


def _sentence(ev: Any) -> str:
    v = ev.value
    return f"{ev.field}: {v}"


def to_contract(store: EvidenceStore) -> dict:
    evidences = []
    for ev in store.items.values():
        if ev.source not in _SOURCE_TYPE:
            continue  # reasoner / fraud outputs are exposed through `fraud` and the decision
        attrs: dict[str, Any] = {"field": ev.field, "value": ev.value}
        if ev.source == "contract":
            attrs["clause_id"] = ev.evidence_id
        evidences.append({"evidence_id": _ev_id(ev.evidence_id), "source_type": _SOURCE_TYPE[ev.source],
                          "source_ref": ev.raw_ref or "", "claim": _sentence(ev),
                          "confidence": ev.confidence, "attributes": attrs})
    fs = store.value("ev-fraud-score") or {"score": 0.0, "signals": []}
    details = []
    for name in fs["signals"]:
        d = store.value(f"ev-fraud-signal-{name}") or {}
        details.append(f"{name}: {d.get('detail', '')}")
    issues = [d for n, d in zip(fs["signals"], details) if n in _CONTRADICTION_SIGNALS]
    if issues:
        status = "inconsistent"
    elif store.errors or not store.has("ev-estimate-amount") or not store.has("ev-image-present"):
        status, issues = "ambiguous", [e.message for e in store.errors] or ["a document or photo is missing"]
    else:
        status = "consistent"
    return {"claim_id": store.claim_id, "domain": "auto", "evidences": evidences,
            "fraud": {"score": fs["score"], "signals": details},
            "consistency": {"status": status, "issues": issues}}
