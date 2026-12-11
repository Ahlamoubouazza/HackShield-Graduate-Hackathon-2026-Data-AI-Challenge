"""Settlement-letter drafter. Uses ONLY the Decision and the EvidenceStore (same rule as the arbiter).

Deterministic templates: every figure and clause quoted comes from the store, so the letter cannot
invent facts. A fraud review is never described as such to the policyholder (clause C-04: a signal is
not proof) - the letter only asks for additional verification.
"""
from __future__ import annotations

from .schemas import Decision, EvidenceStore


def _clause_lines(store: EvidenceStore, decision: Decision) -> list[str]:
    out = []
    for c in decision.citations:
        if c.startswith("C-") and store.has(c):
            ev = store.items[c]
            out.append(f"- {c} ({ev.field}): {ev.value}")
    return out


def draft_letter(decision: Decision, store: EvidenceStore) -> str:
    cid = decision.claim_id
    date = store.value("ev-form-incident-date", "the declared date")
    head = f"VeriClaim Mutual - DRAFT letter (for adjuster approval)\nClaim: {cid}\nIncident date: {date}\n\nDear policyholder,\n\n"
    internal = decision.route == "fraud_review"  # fraud signals/clauses stay in the internal decision file
    clauses = [] if internal else _clause_lines(store, decision)
    cl = ("\nContract clauses relied upon:\n" + "\n".join(clauses) + "\n") if clauses else ""
    refs = [] if internal else [c for c in decision.citations if not c.startswith("ev-fraud")]
    ref = f"\nEvidence references: {', '.join(refs) if refs else 'none'}\n"

    if decision.route == "automatic" and decision.decision == "covered":
        est = store.value("ev-estimate-amount")
        ded = store.value("ev-policy-deductible")
        body = (f"We have reviewed your claim and it is accepted under your collision damage coverage.\n"
                f"Repair estimate: {est:.0f} EUR. Deductible: {ded:.0f} EUR. "
                f"Amount we will settle: {decision.eligible_amount_eur:.0f} EUR.\n")
    elif decision.route == "automatic" and decision.decision == "not_covered":
        body = ("We have reviewed your claim and regret that it cannot be accepted: "
                f"{decision.explanation}\nYou may contact us if you believe a fact was misunderstood.\n")
    elif decision.route == "fraud_review":
        body = ("Your claim requires additional verification before a decision can be made. "
                "A claims specialist will contact you to confirm some details of the declaration and the documents. "
                "This is a routine step and not a conclusion about your claim.\n")
    else:  # human_review
        body = ("We need a little more information to complete your claim. A claims specialist will review your file "
                f"and may ask for additional documents. Reason: {decision.explanation}\n")
    return head + body + cl + ref + "\nSincerely,\nVeriClaim Mutual claims team (synthetic example - fictional insurer)\n"
