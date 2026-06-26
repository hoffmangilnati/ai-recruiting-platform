"""Final decision domain dataclasses (SPEC 7.6, 10, 11, decision 2).

After the three stages, the deterministic decision engine maps the final score
to a band: strong -> auto-accept, fail -> auto-reject, borderline -> a human
decides (HITL #3). ``FinalDecision`` records the computed outcome (and its score
breakdown); ``HumanDecision`` records an admin's explicit call on a borderline
candidate. These describe the ``final_decisions`` / ``human_decisions`` rows
persisted later in Postgres; stored immutably.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class FinalDecision:
    application_id: str
    outcome: str  # OUTCOME_ACCEPTED | OUTCOME_REJECTED | OUTCOME_BORDERLINE
    decided_by: str  # DECIDED_AUTO | DECIDED_HUMAN | DECIDED_PENDING
    final_score: float
    confidence: float
    partial_info: bool
    reason_codes: list[str]
    summary: dict  # per-stage scores/confidences (Final Decision Report, SPEC 12)
    created_at: str


@dataclass(frozen=True)
class HumanDecision:
    application_id: str
    stage: str  # "final" (HITL #3); the earlier gates are post-hoc reviews
    decision: str  # "accept" | "reject"
    admin_id: str | None
    at: str
