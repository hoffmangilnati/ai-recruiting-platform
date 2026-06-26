"""Postgres-backed candidate-message repository (SPEC 4, 11).

Mirrors the in-memory ``InMemoryMessageRepository`` in
``app/repositories/message_repository.py``: same ``save`` /
``get_by_application`` methods, returning the same frozen ``CandidateMessage``
dataclass. One message per application (regenerating replaces the draft), so
``save`` deletes any prior row for the application before inserting. Table:
``candidate_messages``.
"""
from app.db.connection import get_connection
from app.domain.message import CandidateMessage
from app.repositories.postgres.base import as_uuid, to_iso


def _to_message(row) -> CandidateMessage:
    return CandidateMessage(
        application_id=str(row[0]) if row[0] is not None else None,
        type=row[1],
        body=row[2],
        status=row[3],
        sent_by=row[4],
        sent_at=to_iso(row[5]),
        created_at=to_iso(row[6]),
    )


class PgMessageRepository:
    def save(self, message: CandidateMessage) -> CandidateMessage:
        app_uuid = as_uuid(message.application_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                # One message per application: replace any prior draft/sent row.
                cur.execute(
                    "delete from candidate_messages where application_id = %s",
                    (app_uuid,),
                )
                cur.execute(
                    "insert into candidate_messages "
                    "(application_id, type, body, status, sent_by, sent_at, "
                    "created_at) "
                    "values (%s, %s, %s, %s, %s, %s::timestamptz, %s::timestamptz)",
                    (
                        app_uuid,
                        message.type,
                        message.body,
                        message.status,
                        message.sent_by,
                        message.sent_at,
                        message.created_at,
                    ),
                )
        return message

    def get_by_application(self, application_id: str) -> CandidateMessage | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select application_id, type, body, status, sent_by, "
                    "sent_at, created_at from candidate_messages "
                    "where application_id = %s",
                    (as_uuid(application_id),),
                )
                row = cur.fetchone()
        return _to_message(row) if row is not None else None
