"""In-memory append-only audit + system-event repositories (SPEC 17).

This phase is in-memory only; the Supabase/Postgres implementation is a later
phase. Logs are append-only (never updated or deleted) and returned as deep
copies, in insertion order.
"""
import copy

from app.domain.audit import AuditLog, SystemEvent


class InMemoryAuditRepository:
    def __init__(self) -> None:
        self._logs: list[AuditLog] = []

    def add(self, log: AuditLog) -> AuditLog:
        stored = copy.deepcopy(log)
        self._logs.append(stored)
        return copy.deepcopy(stored)

    def list(self, application_id: str | None = None) -> list[AuditLog]:
        logs = self._logs
        if application_id is not None:
            logs = [log for log in logs if log.application_id == application_id]
        return [copy.deepcopy(log) for log in logs]


class InMemorySystemEventRepository:
    def __init__(self) -> None:
        self._events: list[SystemEvent] = []

    def add(self, event: SystemEvent) -> SystemEvent:
        stored = copy.deepcopy(event)
        self._events.append(stored)
        return copy.deepcopy(stored)

    def list(self) -> list[SystemEvent]:
        return [copy.deepcopy(e) for e in self._events]
