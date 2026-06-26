"""Postgres-backed audit-log + system-event repositories (SPEC 17).

Mirrors the in-memory ``InMemoryAuditRepository`` /
``InMemorySystemEventRepository`` in ``app/repositories/audit_repository.py``:
same public methods, returning the same frozen ``AuditLog`` / ``SystemEvent``
dataclasses. Both are append-only and ordered by timestamp. The dataclasses
already carry their own ``id`` and timestamp, so those are inserted as-is.
Tables: ``audit_logs``, ``system_events``.
"""
from psycopg.types.json import Json

from app.db.connection import get_connection
from app.domain.audit import AuditLog, SystemEvent
from app.repositories.postgres.base import as_uuid, to_iso


def _to_audit(row) -> AuditLog:
    return AuditLog(
        id=str(row[0]),
        application_id=str(row[1]) if row[1] is not None else None,
        stage=row[2],
        action=row[3],
        agent=row[4],
        crew=row[5],
        model=row[6],
        detail=row[7] or {},
        ts=to_iso(row[8]),
    )


def _to_event(row) -> SystemEvent:
    return SystemEvent(
        id=str(row[0]),
        type=row[1],
        level=row[2],
        payload=row[3] or {},
        ts=to_iso(row[4]),
    )


class PgAuditRepository:
    def add(self, log: AuditLog) -> AuditLog:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into audit_logs "
                    "(id, application_id, stage, action, agent, crew, model, "
                    "detail, ts) "
                    "values (%s, %s, %s, %s, %s, %s, %s, %s, %s::timestamptz)",
                    (
                        as_uuid(log.id),
                        as_uuid(log.application_id),
                        log.stage,
                        log.action,
                        log.agent,
                        log.crew,
                        log.model,
                        Json(log.detail),
                        log.ts,
                    ),
                )
        return log

    def list(self, application_id: str | None = None) -> list[AuditLog]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                if application_id is None:
                    cur.execute(
                        "select id, application_id, stage, action, agent, crew, "
                        "model, detail, ts from audit_logs order by ts"
                    )
                else:
                    cur.execute(
                        "select id, application_id, stage, action, agent, crew, "
                        "model, detail, ts from audit_logs "
                        "where application_id = %s order by ts",
                        (as_uuid(application_id),),
                    )
                rows = cur.fetchall()
        return [_to_audit(r) for r in rows]


class PgSystemEventRepository:
    def add(self, event: SystemEvent) -> SystemEvent:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into system_events (id, type, level, payload, ts) "
                    "values (%s, %s, %s, %s, %s::timestamptz)",
                    (
                        as_uuid(event.id),
                        event.type,
                        event.level,
                        Json(event.payload),
                        event.ts,
                    ),
                )
        return event

    def list(self) -> list[SystemEvent]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, type, level, payload, ts from system_events "
                    "order by ts"
                )
                rows = cur.fetchall()
        return [_to_event(r) for r in rows]
