"""In-memory repositories for interviews and their evaluations (SPEC 11).

This phase is in-memory only; the Supabase/Postgres implementation is a later
phase. Frozen domain rows are stored and returned as deep copies so callers can
never mutate persisted state. An interview is saved whole on every state
transition (the service rebuilds it immutably).
"""
import copy
import uuid

from app.domain.evaluation import AgentEvaluation
from app.domain.interview import Interview


def new_id() -> str:
    return str(uuid.uuid4())


class InMemoryInterviewRepository:
    def __init__(self) -> None:
        self._interviews: dict[str, Interview] = {}

    def save(self, interview: Interview) -> Interview:
        stored = copy.deepcopy(interview)
        self._interviews[stored.id] = stored
        return copy.deepcopy(stored)

    def get(self, interview_id: str) -> Interview | None:
        interview = self._interviews.get(interview_id)
        return copy.deepcopy(interview) if interview is not None else None

    def get_by_application_and_stage(
        self, application_id: str, stage: str
    ) -> Interview | None:
        for interview in self._interviews.values():
            if interview.application_id == application_id and interview.stage == stage:
                return copy.deepcopy(interview)
        return None

    def list_by_application(self, application_id: str) -> list[Interview]:
        return [
            copy.deepcopy(i)
            for i in self._interviews.values()
            if i.application_id == application_id
        ]


class InMemoryEvaluationRepository:
    def __init__(self) -> None:
        # interview_id -> the stage's two AgentEvaluations.
        self._by_interview: dict[str, list[AgentEvaluation]] = {}

    def save_for_interview(
        self, interview_id: str, evaluations: list[AgentEvaluation]
    ) -> list[AgentEvaluation]:
        stored = copy.deepcopy(evaluations)
        self._by_interview[interview_id] = stored
        return copy.deepcopy(stored)

    def list_by_interview(self, interview_id: str) -> list[AgentEvaluation]:
        return copy.deepcopy(self._by_interview.get(interview_id, []))
