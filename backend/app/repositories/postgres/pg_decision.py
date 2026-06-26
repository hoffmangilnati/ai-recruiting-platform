"""Postgres-backed final + human decision repositories (SPEC 7.6, 11).

Mirrors the in-memory ``InMemoryFinalDecisionRepository`` /
``InMemoryHumanDecisionRepository`` in
``app/repositories/decision_repository.py``: same public methods, returning the
same frozen ``FinalDecision`` / ``HumanDecision`` dataclasses. One
``FinalDecision`` per application (re-finalizing replaces it); human decisions
are append-only. Tables: ``final_decisions``, ``human_decisions``.
"""
from psycopg.types.json import Json

from app.db.connection import get_connection
from app.domain.decision import FinalDecision, HumanDecision
from app.repositories.postgres.base import as_uuid, maybe_uuid, to_float, to_iso


def _to_final(row) -> FinalDecision:
    return FinalDecision(
        application_id=str(row[0]) if row[0] is not None else None,
        outcome=row[1],
        decided_by=row[2],
        final_score=to_float(row[3]),
        confidence=to_float(row[4]),
        partial_info=row[5],
        reason_codes=row[6] or [],
        summary=row[7] or {},
        created_at=to_iso(row[8]),
    )


def _to_human(row) -> HumanDecision:
    return HumanDecision(
        application_id=str(row[0]) if row[0] is not None else None,
        stage=row[1],
        decision=row[2],
        admin_id=str(row[3]) if row[3] is not None else None,
        at=to_iso(row[4]),
    )


class PgFinalDecisionRepository:
    def save(self, decision: FinalDecision) -> FinalDecision:
        app_uuid = as_uuid(decision.application_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                # One final decision per application: replace any prior row.
                cur.execute(
                    "delete from final_decisions where application_id = %s",
                    (app_uuid,),
                )
                cur.execute(
                    "insert into final_decisions "
                    "(application_id, outcome, decided_by, final_score, "
                    "confidence, partial_info, reason_codes, summary) "
                    "values (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        app_uuid,
                        decision.outcome,
                        decision.decided_by,
                        decision.final_score,
                        decision.confidence,
                        decision.partial_info,
                        Json(decision.reason_codes),
                        Json(decision.summary),
                    ),
                )
        return decision

    def get_by_application(self, application_id: str) -> FinalDecision | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select application_id, outcome, decided_by, final_score, "
                    "confidence, partial_info, reason_codes, summary, created_at "
                    "from final_decisions where application_id = %s",
                    (as_uuid(application_id),),
                )
                row = cur.fetchone()
        return _to_final(row) if row is not None else None


class PgHumanDecisionRepository:
    def add(self, decision: HumanDecision) -> HumanDecision:
        # admin_id is a uuid column; tests may pass a non-uuid string -> store
        # NULL rather than fail (the in-memory repo keeps the original string,
        # so the echoed return value below preserves it).
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into human_decisions "
                    "(application_id, stage, decision, admin_id, created_at) "
                    "values (%s, %s, %s, %s, %s::timestamptz)",
                    (
                        as_uuid(decision.application_id),
                        decision.stage,
                        decision.decision,
                        maybe_uuid(decision.admin_id),
                        decision.at,
                    ),
                )
        return decision

    def list_by_application(self, application_id: str) -> list[HumanDecision]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select application_id, stage, decision, admin_id, created_at "
                    "from human_decisions where application_id = %s "
                    "order by created_at",
                    (as_uuid(application_id),),
                )
                rows = cur.fetchall()
        return [_to_human(r) for r in rows]
