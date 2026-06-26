"""In-memory repository for candidate messages (SPEC 11).

This phase is in-memory only; the Supabase/Postgres implementation is a later
phase. One message per application (regenerating replaces the draft). Frozen
rows are stored and returned as deep copies.
"""
import copy

from app.domain.message import CandidateMessage


class InMemoryMessageRepository:
    def __init__(self) -> None:
        self._by_application: dict[str, CandidateMessage] = {}

    def save(self, message: CandidateMessage) -> CandidateMessage:
        stored = copy.deepcopy(message)
        self._by_application[stored.application_id] = stored
        return copy.deepcopy(stored)

    def get_by_application(self, application_id: str) -> CandidateMessage | None:
        message = self._by_application.get(application_id)
        return copy.deepcopy(message) if message is not None else None
