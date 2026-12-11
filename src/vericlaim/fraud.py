"""Explainable fraud-risk aggregator: additive weighted signals, every signal cites its evidence.

A high score routes to *fraud review*, never to an automatic accusation (clause C-04).
"""
from __future__ import annotations

from dataclasses import dataclass

from .agents import zone_from_description
from .contract import Clause, _add_clause
from .schemas import Evidence, EvidenceStore
from .validation import parse_iso

ESTIMATE_GAP_DAYS = 30
HIGH_THRESHOLD = 0.50
MEDIUM_THRESHOLD = 0.25
HEDGE_WORDS = ("alleged", "allegedly", "overnight", "unwitnessed", "unknown", "unclear")
SEVERE_WORDS = ("major", "severe", "total loss", "extensive")


@dataclass
class Signal:
    name: str
    weight: float
    detail: str
    cites: list[str]


def compute_signals(store: EvidenceStore) -> list[Signal]:
    sig: list[Signal] = []
    declared = store.value("ev-form-declared-amount")
    est = store.value("ev-estimate-amount")
    desc = str(store.value("ev-form-description", "")).lower()

    # Declared amount vs repair estimate (graded: weak above x1.25, strong above x2)
    if declared is not None and est:
        ratio = max(declared, est) / min(declared, est) if min(declared, est) > 0 else float("inf")
        if ratio > 2.0:
            sig.append(Signal("amount_mismatch_strong", 0.45,
                              f"declared {declared:.0f} EUR vs estimate {est:.0f} EUR (x{ratio:.1f})",
                              ["ev-form-declared-amount", "ev-estimate-amount"]))
        elif ratio > 1.25:
            sig.append(Signal("amount_mismatch_weak", 0.15,
                              f"declared {declared:.0f} EUR vs estimate {est:.0f} EUR (x{ratio:.1f})",
                              ["ev-form-declared-amount", "ev-estimate-amount"]))

    # Hedged / unwitnessed narrative
    hits = [w for w in HEDGE_WORDS if w in desc]
    if hits:
        sig.append(Signal("hedged_narrative", 0.20, f"description uses unverifiable wording: {', '.join(hits)}",
                          ["ev-form-description"]))

    # Severity wording contradicts a small estimate
    if est is not None and any(w in desc for w in SEVERE_WORDS) and est < 3000:
        sig.append(Signal("severity_vs_estimate", 0.20,
                          f"description claims severe damage but the estimate is only {est:.0f} EUR",
                          ["ev-form-description", "ev-estimate-amount"]))

    # Estimate document dated before the incident
    d_inc, d_est = parse_iso(store.value("ev-form-incident-date")), parse_iso(store.value("ev-estimate-date"))
    # A small gap is tolerated (the supplied pack reuses one estimate across claims); a large one is a contradiction.
    if d_inc and d_est and (d_inc - d_est).days > ESTIMATE_GAP_DAYS:
        sig.append(Signal("estimate_before_incident", 0.50,
                          f"estimate dated {d_est} precedes the declared incident {d_inc} by {(d_inc - d_est).days} days",
                          ["ev-estimate-date", "ev-form-incident-date"]))

    # Photo zone contradicts narrative
    zone_img, zone_txt = store.value("ev-image-damage-zone"), zone_from_description(desc)
    if zone_img and zone_txt and zone_img != zone_txt:
        sig.append(Signal("photo_vs_narrative", 0.30,
                          f"photo shows {zone_img} damage, narrative says {zone_txt}",
                          ["ev-image-damage-zone", "ev-form-description"]))

    # Incident shortly after the policy started
    start = parse_iso(store.value("ev-policy-effective-from"))
    if d_inc and start and 0 <= (d_inc - start).days <= 30:
        sig.append(Signal("recent_policy_start", 0.20,
                          f"incident {(d_inc - start).days} days after policy start",
                          ["ev-form-incident-date", "ev-policy-effective-from"]))
    return sig


def fraud_aggregator(store: EvidenceStore, clauses: dict[str, Clause]) -> None:
    signals = compute_signals(store)
    score = min(1.0, round(sum(s.weight for s in signals), 2))
    missing_core = not store.has("ev-estimate-amount")
    if score >= HIGH_THRESHOLD:
        risk = "high"
    elif score >= MEDIUM_THRESHOLD:
        risk = "medium"
    elif missing_core or store.has_error("invalid_input", "extraction_failed", "low_quality"):
        risk = "unknown"  # not enough evidence to call it low
    else:
        risk = "low"
    for s in signals:
        store.add(Evidence(evidence_id=f"ev-fraud-signal-{s.name}", source="fraud", field=s.name,
                           value={"weight": s.weight, "detail": s.detail, "cites": s.cites}))
    if signals:
        _add_clause(store, clauses, "C-04")
    store.add(Evidence(evidence_id="ev-fraud-score", source="fraud", field="fraud_score",
                       value={"score": score, "risk": risk, "signals": [s.name for s in signals]}))
