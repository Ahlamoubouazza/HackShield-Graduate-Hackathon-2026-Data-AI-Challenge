"""Typed contracts shared by all agents: Claim, Policy, EvidenceStore, Decision."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# ---- error states (ARCHITECTURE.md) ---------------------------------------
INVALID_INPUT = "invalid_input"
LOW_QUALITY = "low_quality"
EXTRACTION_FAILED = "extraction_failed"
CITATION_INVALID = "citation_invalid"
NEEDS_HUMAN_REVIEW = "needs_human_review"


class Incident(BaseModel):
    date: str
    type: str
    description: str = ""


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    incident: Incident
    estimated_amount_eur: float = Field(ge=0)
    attachments: list[str] = Field(default_factory=list)
    reported_by: str = "policyholder"


class Policy(BaseModel):
    policy_id: str
    product: str
    effective_from: str
    effective_to: str
    coverage: list[str]
    deductible_eur: float = Field(ge=0)


class Evidence(BaseModel):
    """One structured finding. `evidence_id` is what decisions must cite."""

    evidence_id: str
    source: Literal["form", "policy", "estimate", "image", "contract", "reasoner", "fraud"]
    field: str
    value: Any
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    raw_ref: Optional[str] = None  # attachment name or clause id, for traceability


class PipelineError(BaseModel):
    code: Literal["invalid_input", "low_quality", "extraction_failed", "citation_invalid"]
    message: str
    agent: str = "orchestrator"


class EvidenceStore(BaseModel):
    """The ONLY thing the arbiter is allowed to read."""

    claim_id: str
    items: dict[str, Evidence] = Field(default_factory=dict)
    errors: list[PipelineError] = Field(default_factory=list)

    def add(self, ev: Evidence) -> Evidence:
        if ev.evidence_id in self.items:
            raise ValueError(f"duplicate evidence_id {ev.evidence_id}")
        self.items[ev.evidence_id] = ev
        return ev

    def has(self, evidence_id: str) -> bool:
        return evidence_id in self.items

    def value(self, evidence_id: str, default: Any = None) -> Any:
        ev = self.items.get(evidence_id)
        return ev.value if ev is not None else default

    def error(self, code: str, message: str, agent: str = "orchestrator") -> None:
        self.errors.append(PipelineError(code=code, message=message, agent=agent))

    def has_error(self, *codes: str) -> bool:
        return any(e.code in codes for e in self.errors)


CoverageDecision = Literal["covered", "not_covered", "undetermined"]
Route = Literal["automatic", "human_review", "fraud_review"]
FraudRisk = Literal["low", "medium", "high", "unknown"]


class Decision(BaseModel):
    claim_id: str
    decision: CoverageDecision
    route: Route
    fraud_score: float = Field(ge=0.0, le=1.0)
    fraud_risk: FraudRisk
    fraud_signals: list[str] = Field(default_factory=list)
    eligible_amount_eur: Optional[float] = None
    citations: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_human_review: bool
    explanation: str
    error_states: list[str] = Field(default_factory=list)
