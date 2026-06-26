"""Audit service: append-only recording of pipeline actions (SPEC 17).

A single shared singleton other services call to record significant actions
(screening completed, interview evaluated, final decision, human decision,
message sent) and, from the real LLM engines, individual model calls. The admin
audit view reads it back. Recording never raises into the caller's happy path —
auditing must not break the pipeline.
"""
import uuid
from datetime import datetime, timezone

from app.domain.audit import AuditLog, SystemEvent
from app.repositories.audit_repository import (
    InMemoryAuditRepository,
    InMemorySystemEventRepository,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuditService:
    def __init__(
        self,
        logs: InMemoryAuditRepository,
        events: InMemorySystemEventRepository,
    ) -> None:
        self._logs = logs
        self._events = events

    def record(
        self,
        application_id: str | None,
        stage: str,
        action: str,
        *,
        agent: str | None = None,
        crew: str | None = None,
        model: str | None = None,
        detail: dict | None = None,
    ) -> AuditLog | None:
        try:
            return self._logs.add(
                AuditLog(
                    id=str(uuid.uuid4()),
                    application_id=application_id,
                    stage=stage,
                    action=action,
                    agent=agent,
                    crew=crew,
                    model=model,
                    detail=detail or {},
                    ts=_now(),
                )
            )
        except Exception:
            # Auditing must never break the pipeline action it records.
            return None

    def record_event(self, event_type: str, level: str, payload: dict | None = None):
        try:
            return self._events.add(
                SystemEvent(
                    id=str(uuid.uuid4()),
                    type=event_type,
                    level=level,
                    payload=payload or {},
                    ts=_now(),
                )
            )
        except Exception:
            return None

    def list_logs(self, application_id: str | None = None) -> list[AuditLog]:
        return self._logs.list(application_id)


# Shared in-memory singleton for this phase (single process). Replaced by a
# Supabase-backed repository in a later phase.
_audit_repo = InMemoryAuditRepository()
_event_repo = InMemorySystemEventRepository()
audit_service = AuditService(_audit_repo, _event_repo)
