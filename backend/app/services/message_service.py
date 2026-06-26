"""Candidate message service: draft -> admin review -> send (SPEC 4, decision 4).

A message is generated as a DRAFT from the resolved final decision; an admin may
edit the body and must explicitly send it (never auto-sent). Sending only marks
the message ``sent`` with a timestamp — actual email delivery is out of MVP scope
(SPEC 1.5). Reuses the pipeline singletons as the source of truth; inputs are
never mutated.
"""
from dataclasses import replace
from datetime import datetime, timezone

from app.domain.message import (
    MESSAGE_ACCEPT,
    MESSAGE_REJECT,
    STATUS_DRAFT,
    STATUS_SENT,
    CandidateMessage,
)
from app.repositories.message_repository import InMemoryMessageRepository
from app.services.application_service import application_service
from app.services.audit_service import audit_service
from app.services.blueprint_service import blueprint_service
from app.services.decision_engine import OUTCOME_ACCEPTED, OUTCOME_REJECTED
from app.services.final_decision_service import final_decision_service
from app.services.message_generator import generate_message

_OUTCOME_TO_TYPE = {OUTCOME_ACCEPTED: MESSAGE_ACCEPT, OUTCOME_REJECTED: MESSAGE_REJECT}


class MessageError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MessageService:
    def __init__(self, messages: InMemoryMessageRepository) -> None:
        self._messages = messages

    def generate_draft(self, application_id: str) -> CandidateMessage:
        decision = final_decision_service.get_final_decision(application_id)
        if decision is None:
            raise MessageError("no final decision for this application")
        message_type = _OUTCOME_TO_TYPE.get(decision.outcome)
        if message_type is None:
            # Borderline / pending: can't draft until a final outcome exists.
            raise MessageError("final decision is not resolved yet")

        application = application_service.get_application(application_id)
        candidate = (
            application_service._candidates.get(application.candidate_id)
            if application is not None
            else None
        )
        job = (
            blueprint_service.get_job(application.job_id)
            if application is not None
            else None
        )
        body = generate_message(
            message_type,
            candidate.full_name if candidate is not None else None,
            job.title if job is not None else None,
        )
        draft = CandidateMessage(
            application_id=application_id,
            type=message_type,
            body=body,
            status=STATUS_DRAFT,
            sent_by=None,
            sent_at=None,
            created_at=_now(),
        )
        return self._messages.save(draft)

    def get_message(self, application_id: str) -> CandidateMessage | None:
        return self._messages.get_by_application(application_id)

    def send(
        self,
        application_id: str,
        body: str | None = None,
        sent_by: str | None = None,
    ) -> CandidateMessage:
        message = self._messages.get_by_application(application_id)
        if message is None:
            raise MessageError("no draft to send")
        if message.status == STATUS_SENT:
            raise MessageError("message already sent")
        # The admin may edit the body before approving; blank keeps the draft.
        final_body = body.strip() if isinstance(body, str) and body.strip() else message.body
        sent = replace(
            message,
            body=final_body,
            status=STATUS_SENT,
            sent_by=sent_by,
            sent_at=_now(),
        )
        saved = self._messages.save(sent)
        audit_service.record(
            application_id,
            "message",
            "message_sent",
            detail={"type": saved.type, "sent_by": sent_by},
        )
        return saved


# Shared in-memory singleton for this phase (single process). Replaced by a
# Supabase-backed repository in a later phase.
_message_repo = InMemoryMessageRepository()
message_service = MessageService(_message_repo)
