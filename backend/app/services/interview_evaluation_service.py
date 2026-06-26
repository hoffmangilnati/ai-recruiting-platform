"""Interview evaluation service: runs a delivered interview through its Crew.

Orchestrates Crew #2 (first interview) / Crew #3 (executive interview): it takes
a delivered interview, moves it Evaluation In Progress -> Evaluated, runs the two
equal-weight agents through an ``InterviewEngine`` over the transcript + shared
context, and persists their ``AgentEvaluation``s (SPEC 7.3, 7.4, appendix ב').

The default engine is the deterministic ``FakeInterviewEngine`` so evaluation
runs without any LLM credentials; the real CrewAI engine is injected in
production. Aggregating these across stages into a final decision is P5.
"""
from app.domain.evaluation import AgentEvaluation
from app.domain.interview import DELIVERED_STATUSES, EVALUATED, EVALUATION_IN_PROGRESS
from app.repositories.interview_repository import InMemoryEvaluationRepository
from app.services.application_service import application_service
from app.services.audit_service import audit_service
from app.services.interview_engine import FakeInterviewEngine, InterviewEngine
from app.services.interview_service import interview_service, transcript
from app.services.shared_context import build_shared_context


class InterviewEvaluationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InterviewEvaluationService:
    def __init__(self, evaluations: InMemoryEvaluationRepository) -> None:
        self._evaluations = evaluations

    def evaluate_interview(
        self, interview_id: str, engine: InterviewEngine | None = None
    ) -> list[AgentEvaluation]:
        interview = interview_service.get_interview(interview_id)
        if interview is None:
            raise InterviewEvaluationError("interview not found")
        if interview.status not in DELIVERED_STATUSES:
            raise InterviewEvaluationError(
                f"interview is not ready for evaluation (status: {interview.status})"
            )

        prior_status = interview.status
        interview_service.set_status(interview_id, EVALUATION_IN_PROGRESS)

        application = application_service._applications.get(interview.application_id)
        context = build_shared_context(application) if application is not None else {}
        context["transcript"] = transcript(interview)

        try:
            evaluations = list(
                (engine or FakeInterviewEngine()).evaluate(interview, context)
            )
        except Exception:
            # Don't strand the interview in Evaluation In Progress (which would
            # block re-evaluation); restore the delivered status so it can retry.
            interview_service.set_status(interview_id, prior_status)
            raise

        saved = self._evaluations.save_for_interview(interview_id, evaluations)
        interview_service.set_status(interview_id, EVALUATED)

        audit_service.record(
            interview.application_id,
            interview.stage,
            "interview_evaluated",
            crew=saved[0].crew_name if saved else None,
            detail={
                "agents": [
                    {
                        "agent": e.agent_name,
                        "overall_score": e.overall_score,
                        "partial": e.partial,
                    }
                    for e in saved
                ]
            },
        )
        return saved

    def get_evaluations(self, interview_id: str) -> list[AgentEvaluation]:
        return self._evaluations.list_by_interview(interview_id)


# Shared in-memory singleton for this phase (single process). Replaced by a
# Supabase-backed repository in a later phase.
_evaluation_repo = InMemoryEvaluationRepository()
interview_evaluation_service = InterviewEvaluationService(_evaluation_repo)
