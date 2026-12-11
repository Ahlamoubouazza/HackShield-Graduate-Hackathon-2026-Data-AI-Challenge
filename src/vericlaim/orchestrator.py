"""Deterministic coordinator: fixed step order, per-agent error isolation, timing, audit.

An LLM never decides which control steps run (ARCHITECTURE.md). An agent crash is recorded as
`extraction_failed` and the claim is routed to a human, never silently dropped.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from .agents import estimate_agent, form_agent, image_agent
from .arbiter import arbiter, audit
from .contract import Clause, contract_reasoner, load_clauses
from .fraud import fraud_aggregator
from .schemas import Decision, EvidenceStore, Policy
from .validation import validate_claim


@dataclass
class Result:
    decision: Decision
    store: EvidenceStore
    timings_ms: dict[str, float] = field(default_factory=dict)
    agent_failures: list[str] = field(default_factory=list)

    @property
    def total_ms(self) -> float:
        return sum(self.timings_ms.values())


def load_dataset(dataset_dir: Path) -> tuple[list[dict], dict[str, Policy], dict[str, Clause], list[dict]]:
    claims = json.loads((dataset_dir / "claims.json").read_text(encoding="utf-8"))
    policies = {p["policy_id"]: Policy.model_validate(p)
                for p in json.loads((dataset_dir / "policies.json").read_text(encoding="utf-8"))}
    contract = next((dataset_dir / "contracts").glob("*.md"))
    expected_path = dataset_dir / "expected-results.json"
    expected = json.loads(expected_path.read_text(encoding="utf-8")) if expected_path.exists() else []
    return claims, policies, load_clauses(contract), expected


def run_claim(raw: dict[str, Any], policies: dict[str, Policy], clauses: dict[str, Clause],
              base_dir: Path, agent_overrides: Optional[dict[str, Callable]] = None) -> Result:
    """Full pipeline for one claim. `agent_overrides` lets tests inject a failing agent."""
    ov = agent_overrides or {}
    store = EvidenceStore(claim_id=str(raw.get("claim_id", "UNKNOWN")))
    timings: dict[str, float] = {}
    failures: list[str] = []

    def step(name: str, fn: Callable, *args) -> Any:
        t0 = time.perf_counter()
        try:
            return (ov.get(name) or fn)(*args)
        except Exception as exc:  # isolate: one agent crash must not kill the claim
            failures.append(name)
            store.error("extraction_failed", f"{name} crashed: {type(exc).__name__}", name)
            return None
        finally:
            timings[name] = (time.perf_counter() - t0) * 1000

    claim, policy, usable = step("validation", validate_claim, raw, policies, base_dir, store) or (None, None, [])
    if claim is not None:
        step("form_agent", form_agent, claim, policy, store)
        step("estimate_agent", estimate_agent, usable, store)
        step("image_agent", image_agent, usable, store)
        step("contract_reasoner", contract_reasoner, store, clauses)
        step("fraud_aggregator", fraud_aggregator, store, clauses)

    decision = step("arbiter", arbiter, store)
    if decision is None:  # arbiter itself failed -> safe fallback
        decision = Decision(claim_id=store.claim_id, decision="undetermined", route="human_review",
                            fraud_score=0.0, fraud_risk="unknown", confidence=0.0,
                            needs_human_review=True, explanation="Arbiter failure; sent to human review.",
                            error_states=sorted({e.code for e in store.errors}))

    # Auditor: a citation that is not in the EvidenceStore invalidates the decision.
    bad = audit(store, decision)
    if bad:
        store.error("citation_invalid", f"unknown evidence cited: {bad}", "auditor")
        decision = decision.model_copy(update={
            "decision": "undetermined", "route": "human_review", "needs_human_review": True,
            "citations": [c for c in decision.citations if store.has(c)], "confidence": 0.0,
            "error_states": sorted({*decision.error_states, "citation_invalid"}),
            "explanation": f"Decision rejected: cited evidence missing from EvidenceStore {bad}. Human review."})
    return Result(decision=decision, store=store, timings_ms=timings, agent_failures=failures)
