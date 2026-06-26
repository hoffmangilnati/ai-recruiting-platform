"""Candidate message domain (SPEC 4, 11, decision 4).

Accept and reject messages are generated as DRAFTS; an admin reviews, optionally
edits, and explicitly sends them (never auto-sent). The body is professional and
non-discriminatory and never exposes internal scores or sensitive logic
(SPEC 18). Describes the ``candidate_messages`` rows persisted later in Postgres;
stored immutably.
"""
from dataclasses import dataclass

MESSAGE_ACCEPT = "accept"
MESSAGE_REJECT = "reject"

STATUS_DRAFT = "draft"
STATUS_SENT = "sent"


@dataclass(frozen=True)
class CandidateMessage:
    application_id: str
    type: str  # MESSAGE_ACCEPT | MESSAGE_REJECT
    body: str
    status: str  # STATUS_DRAFT | STATUS_SENT
    sent_by: str | None
    sent_at: str | None
    created_at: str
