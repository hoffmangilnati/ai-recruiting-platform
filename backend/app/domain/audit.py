"""Audit + system event domain (SPEC 17).

Every significant pipeline action is recorded append-only for traceability —
"why was this decision made", agent comparison, consistency and bias review. An
``AuditLog`` row links an action to its evidence (scores, recommendation, and for
real LLM calls the prompt/model/params/output/duration). Stored immutably.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AuditLog:
    id: str
    application_id: str | None
    stage: str  # "screening" | "first" | "executive" | "final" | "message"
    action: str  # e.g. "screening_completed", "final_decision", "message_sent"
    agent: str | None
    crew: str | None
    model: str | None
    detail: dict  # action-specific evidence (scores / prompt+output / outcome)
    ts: str


@dataclass(frozen=True)
class SystemEvent:
    id: str
    type: str  # e.g. "error", "retry"
    level: str  # "info" | "warning" | "error"
    payload: dict = field(default_factory=dict)
    ts: str = ""
