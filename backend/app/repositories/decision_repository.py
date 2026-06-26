"""In-memory repositories for final and human decisions (SPEC 11).

This phase is in-memory only; the Supabase/Postgres implementation is a later
phase. One FinalDecision per application (re-finalizing replaces it); human
decisions are append-only (the audit trail of HITL #3 calls). Frozen rows are
stored and returned as deep copies.
"""
import copy

from app.domain.decision import FinalDecision, HumanDecision


class InMemoryFinalDecisionRepository:
    def __init__(self) -> None:
        self._by_application: dict[str, FinalDecision] = {}

    def save(self, decision: FinalDecision) -> FinalDecision:
        stored = copy.deepcopy(decision)
        self._by_application[stored.application_id] = stored
        return copy.deepcopy(stored)

    def get_by_application(self, application_id: str) -> FinalDecision | None:
        decision = self._by_application.get(application_id)
        return copy.deepcopy(decision) if decision is not None else None


class InMemoryHumanDecisionRepository:
    def __init__(self) -> None:
        self._decisions: list[HumanDecision] = []

    def add(self, decision: HumanDecision) -> HumanDecision:
        stored = copy.deepcopy(decision)
        self._decisions.append(stored)
        return copy.deepcopy(stored)

    def list_by_application(self, application_id: str) -> list[HumanDecision]:
        return [
            copy.deepcopy(d)
            for d in self._decisions
            if d.application_id == application_id
        ]
