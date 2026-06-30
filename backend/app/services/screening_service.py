"""Screening service: orchestrates Crew #1 over an application (SPEC 6, 7.2, 7.6).

``run_screening`` is invoked explicitly (never from candidate intake, which must
leave new applications at ``Applied`` for the P2 tests). It moves the application
to ``Resume Screening In Progress``, builds the Shared Context, runs the two
equal-weight screening agents through an engine, aggregates them deterministically
via the Decision Engine, persists a ``ScreeningReport``, and sets the next status:

* hard gate failed (a missing critical must-have) -> ``Rejected After Screening``;
* otherwise -> ``Awaiting Human Review 1`` (a human decides; a positive AI
  recommendation never auto-promotes — SPEC decisions).

The default engine is the deterministic ``FakeScreeningEngine`` so screening runs
without any LLM credentials (the real CrewAI engine is injected in production).

Reuses the shared ``application_service`` and ``blueprint_service`` singletons so
it reads the same source of truth as candidate intake and the admin. Inputs are
never mutated: the status change produces a new frozen ``Application``.
"""
from datetime import datetime, timezone

from app.domain.candidate import Application
from app.domain.screening import ScreeningReport
from app.repositories.factory import make_screening_repo
from app.repositories.screening_repository import InMemoryScreeningRepository
from app.services.application_service import application_service
from app.services.audit_service import audit_service
from app.services.blueprint_service import blueprint_service
from app.services.decision_engine import aggregate_screening
from app.services.screening_engine import FakeScreeningEngine, ScreeningEngine
from app.services.shared_context import build_shared_context

# Candidate Lifecycle statuses this service drives (SPEC appendix א').
SCREENING_IN_PROGRESS = "Resume Screening In Progress"
AWAITING_HUMAN_REVIEW_1 = "Awaiting Human Review 1"
REJECTED_AFTER_SCREENING = "Rejected After Screening"


class ScreeningError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ScreeningService:
    def __init__(self, reports: InMemoryScreeningRepository) -> None:
        self._reports = reports

    def run_screening(
        self, application_id: str, engine: ScreeningEngine | None = None
    ) -> ScreeningReport:
        application = application_service._applications.get(application_id)
        if application is None:
            raise ScreeningError("application not found")

        # Move to in-progress before running the agents (SPEC appendix א').
        prior_status = application.status
        self._set_status(application, SCREENING_IN_PROGRESS)

        shared_context = build_shared_context(application)
        version = blueprint_service.get_active_blueprint(application.job_id)
        blueprint_payload = version.payload if version is not None else {}

        try:
            hr, senior = (engine or FakeScreeningEngine()).screen(shared_context)
        except Exception:
            # Don't strand the application in "in progress" (which would block
            # retrying); restore the prior status, mirroring
            # interview_evaluation_service's same failure-recovery pattern.
            self._set_status(application, prior_status)
            raise
        decision = aggregate_screening(hr, senior, blueprint_payload)

        report = ScreeningReport(
            application_id=application_id,
            hr=hr,
            senior=senior,
            total_score=decision["total_score"],
            recommendation=decision["recommendation"],
            confidence=decision["confidence"],
            partial=False,
            created_at=_now(),
        )
        saved = self._reports.save_report(report)

        audit_service.record(
            application_id,
            "screening",
            "screening_completed",
            detail={
                "total_score": decision["total_score"],
                "recommendation": decision["recommendation"],
                "hard_gate_failed": decision["hard_gate_failed"],
                "confidence": decision["confidence"],
            },
        )

        # The hard gate auto-rejects before interview; otherwise a human reviews.
        # A positive AI recommendation never auto-promotes (SPEC decisions).
        next_status = (
            REJECTED_AFTER_SCREENING
            if decision["hard_gate_failed"]
            else AWAITING_HUMAN_REVIEW_1
        )
        self._set_status(application, next_status)
        return saved

    def get_report(self, application_id: str) -> ScreeningReport | None:
        return self._reports.get_report_by_application(application_id)

    @staticmethod
    def _set_status(application: Application, status: str) -> Application:
        # Drive the status through the repository so it works for both the
        # in-memory and the Postgres-backed application repositories.
        updated = application_service.set_status(application.id, status)
        return updated if updated is not None else application


# Shared module-level singleton (Postgres when DATABASE_URL is set, else in-memory).
screening_service = ScreeningService(make_screening_repo())
