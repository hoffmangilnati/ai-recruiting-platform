"""Continuous-session orchestration (SPEC 2.1, decision 11, appendix א').

Drives the single continuous candidate session: apply -> screen -> interview 1 ->
interview 2 -> final decision. The two HITL gates are post-hoc admin review
queues (``Awaiting Human Review 1/2``) — they do NOT block the candidate, so the
pipeline flows straight through them. ``advance`` runs every automatic step until
the next one needs candidate input (a live interview) or the process is terminal;
it is idempotent, so the stateless frontend can call it after each step and a
refresh never double-runs work. The deterministic Fake engines make the whole
flow runnable (and tested) without any LLM credentials.
"""
import os

from app.domain.candidate import APPLIED
from app.domain.interview import (
    DELIVERED_STATUSES,
    EVALUATED,
    STAGE_EXECUTIVE,
    STAGE_FIRST,
)
from app.services.application_service import application_service
from app.services.decision_engine import OUTCOME_ACCEPTED, OUTCOME_REJECTED
from app.services.final_decision_service import final_decision_service
from app.services.interview_engine import InterviewEngine, RealCrewInterviewEngine
from app.services.interview_evaluation_service import interview_evaluation_service
from app.services.interview_service import interview_service
from app.services.message_service import MessageError, message_service
from app.services.screening_engine import RealCrewScreeningEngine, ScreeningEngine
from app.services.screening_service import (
    AWAITING_HUMAN_REVIEW_1,
    screening_service,
)


def _screening_engine() -> ScreeningEngine | None:
    """Real engine when LLM_API_KEY is set; otherwise the service's Fake default."""
    if os.environ.get("LLM_API_KEY"):
        return RealCrewScreeningEngine()
    return None


def _interview_engine() -> InterviewEngine | None:
    """Real engine when LLM_API_KEY is set; otherwise the service's Fake default."""
    if os.environ.get("LLM_API_KEY"):
        return RealCrewInterviewEngine()
    return None

# Candidate Lifecycle statuses the pipeline moves through (SPEC appendix א').
FIRST_INTERVIEW_IN_PROGRESS = "First Interview In Progress"
AWAITING_HUMAN_REVIEW_2 = "Awaiting Human Review 2"
EXECUTIVE_INTERVIEW_IN_PROGRESS = "Executive Interview In Progress"

# Safety bound on the auto-advance loop (far above the real step count).
_MAX_STEPS = 12


class OrchestrationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class OrchestrationService:
    def advance(self, application_id: str) -> dict:
        application = application_service.get_application(application_id)
        if application is None:
            raise OrchestrationError("application not found")

        for _ in range(_MAX_STEPS):
            current = application_service.get_application(application_id)
            if current is None or not self._step(application_id, current.status):
                break
        return self.state(application_id)

    def _step(self, application_id: str, status: str) -> bool:
        """Run one automatic transition. Returns True if the pipeline may advance
        again, False when it must stop (candidate input needed or terminal)."""
        if status == APPLIED:
            screening_service.run_screening(application_id, engine=_screening_engine())
            return True
        if status == AWAITING_HUMAN_REVIEW_1:
            # Screening passed: HITL #1 is a post-hoc queue, so begin interview 1.
            interview_service.start_interview(application_id, STAGE_FIRST)
            application_service.set_status(application_id, FIRST_INTERVIEW_IN_PROGRESS)
            return False  # candidate must now answer
        if status == FIRST_INTERVIEW_IN_PROGRESS:
            return self._evaluate_if_delivered(
                application_id, STAGE_FIRST, AWAITING_HUMAN_REVIEW_2
            )
        if status == AWAITING_HUMAN_REVIEW_2:
            interview_service.start_interview(application_id, STAGE_EXECUTIVE)
            application_service.set_status(
                application_id, EXECUTIVE_INTERVIEW_IN_PROGRESS
            )
            return False  # candidate must now answer
        if status == EXECUTIVE_INTERVIEW_IN_PROGRESS:
            return self._finalize_if_delivered(application_id)
        return False  # Rejected After Screening / Accepted / Rejected / pending

    def _evaluate_if_delivered(
        self, application_id: str, stage: str, next_status: str
    ) -> bool:
        interview = interview_service.get_by_application_and_stage(application_id, stage)
        if interview is None or interview.status not in DELIVERED_STATUSES:
            return False  # still being answered (or not started)
        interview_evaluation_service.evaluate_interview(
            interview.id, engine=_interview_engine()
        )
        application_service.set_status(application_id, next_status)
        return True

    def _finalize_if_delivered(self, application_id: str) -> bool:
        interview = interview_service.get_by_application_and_stage(
            application_id, STAGE_EXECUTIVE
        )
        if interview is None or interview.status not in DELIVERED_STATUSES:
            return False
        if interview.status != EVALUATED:
            interview_evaluation_service.evaluate_interview(
                interview.id, engine=_interview_engine()
            )
        decision = final_decision_service.finalize(application_id)
        # Auto outcomes get a ready-to-review message draft; borderline waits for
        # the admin's HITL #3 call before a draft is generated.
        if decision.outcome in (OUTCOME_ACCEPTED, OUTCOME_REJECTED):
            try:
                message_service.generate_draft(application_id)
            except MessageError:
                pass
        return False  # terminal for the candidate

    def state(self, application_id: str) -> dict:
        base = application_service.get_state(application_id)
        application = application_service.get_application(application_id)
        if base is None or application is None:
            raise OrchestrationError("application not found")
        # Surface the active interview id so the candidate frontend can navigate.
        interview_id = None
        status = application.status
        stage = (
            STAGE_FIRST
            if status == FIRST_INTERVIEW_IN_PROGRESS
            else STAGE_EXECUTIVE
            if status == EXECUTIVE_INTERVIEW_IN_PROGRESS
            else None
        )
        if stage is not None:
            interview = interview_service.get_by_application_and_stage(
                application_id, stage
            )
            interview_id = interview.id if interview is not None else None
        return {**base, "interview_id": interview_id}


orchestration_service = OrchestrationService()
