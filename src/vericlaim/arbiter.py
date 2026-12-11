"""Auditor + blind arbiter. Both read ONLY the EvidenceStore (never raw files)."""
from __future__ import annotations

from .schemas import Decision, Evidence, EvidenceStore


def audit(store: EvidenceStore, decision: Decision) -> list[str]:
    """Consistency auditor: every citation must exist in the store."""
    return [c for c in decision.citations if not store.has(c)]


def _fraud_summary(store: EvidenceStore) -> dict:
    return store.value("ev-fraud-score") or {"score": 0.0, "risk": "unknown", "signals": []}


def arbiter(store: EvidenceStore) -> Decision:
    fraud = _fraud_summary(store)
    verdict = store.value("ev-coverage-verdict") or {}
    v = verdict.get("verdict", "undetermined")
    clauses = [c for c in verdict.get("clauses", []) if store.has(c)]
    signal_ids = [f"ev-fraud-signal-{s}" for s in fraud["signals"]]
    states = sorted({e.code for e in store.errors})
    base = dict(claim_id=store.claim_id, fraud_score=fraud["score"], fraud_risk=fraud["risk"],
                fraud_signals=fraud["signals"], error_states=states)

    # 1) blocking input problems -> human
    if store.has_error("invalid_input", "extraction_failed", "low_quality") or not verdict:
        msgs = "; ".join(e.message for e in store.errors) or "no coverage verdict available"
        return Decision(**base, decision="undetermined", route="human_review", citations=[],
                        confidence=0.9, needs_human_review=True,
                        explanation=f"Claim cannot be assessed automatically: {msgs}. Sent to human review.")

    # 2) high fraud risk -> fraud review, never an accusation (C-04)
    if fraud["risk"] == "high":
        cites = _unique(clauses + (["C-04"] if store.has("C-04") else []) + signal_ids)
        details = "; ".join(store.items[i].value["detail"] for i in signal_ids)
        return Decision(**base, decision="undetermined", route="fraud_review", citations=cites,
                        confidence=0.75, needs_human_review=True,
                        explanation=("Material contradictions require a fraud review (clause C-04). "
                                     f"Signals: {details}. These are indicators, not proof of fraud."))

    # 3) missing evidence -> human review (C-03)
    if v == "undetermined":
        return Decision(**base, decision="undetermined", route="human_review",
                        citations=_unique(clauses), confidence=0.8, needs_human_review=True,
                        explanation=f"Human review required: {verdict.get('reason', 'undetermined')} (clause C-03).")

    # 4) excluded -> automatic decline with clause citation
    if v == "not_covered":
        conf = 0.9 if fraud["risk"] == "low" else 0.6
        return Decision(**base, decision="not_covered", route="automatic" if fraud["risk"] == "low" else "human_review",
                        citations=_unique(clauses), confidence=conf, needs_human_review=fraud["risk"] != "low",
                        explanation=f"Not covered: {verdict['reason']}.")

    # 5) covered
    eligible = store.value("ev-eligible-amount")
    if fraud["risk"] == "medium":
        # not auto-accepted: stays `undetermined` until a human checks the fraud signals (consistent with C-04)
        return Decision(**base, decision="undetermined", route="human_review", eligible_amount_eur=eligible,
                        citations=_unique(clauses + signal_ids), confidence=0.6, needs_human_review=True,
                        explanation=f"Covered in principle ({verdict['reason']}) but medium fraud risk: human check required.")
    return Decision(**base, decision="covered", route="automatic", eligible_amount_eur=eligible,
                    citations=_unique(clauses + ["ev-form-incident-date", "ev-estimate-amount"]),
                    confidence=0.9, needs_human_review=False,
                    explanation=f"Covered: {verdict['reason']}. Eligible amount {eligible:.0f} EUR.")


def _unique(items: list[str]) -> list[str]:
    seen: list[str] = []
    for i in items:
        if i not in seen:
            seen.append(i)
    return seen
