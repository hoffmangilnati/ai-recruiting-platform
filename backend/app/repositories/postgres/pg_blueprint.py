"""Postgres-backed job and blueprint-version repositories (SPEC 8, 11).

Mirrors the in-memory ``InMemoryJobRepository`` / ``InMemoryBlueprintRepository``
in ``app/repositories/blueprint_repository.py``: same public methods, returning
the same frozen ``Job`` / ``BlueprintVersion`` dataclasses. Tables: ``jobs`` and
``job_blueprint_versions``.
"""
from psycopg.types.json import Json

from app.db.connection import get_connection
from app.repositories.blueprint_repository import (
    BlueprintRepository,
    BlueprintVersion,
    Job,
    JobRepository,
)
from app.repositories.postgres.base import as_uuid, to_iso

_JOB_COLS = "id, title, status, current_version_no, created_at"
_VERSION_COLS = "job_id, version_no, payload, is_active, created_at"


def _to_job(row) -> Job:
    return Job(
        id=str(row[0]),
        title=row[1],
        status=row[2],
        current_version_no=row[3],
        created_at=to_iso(row[4]),
    )


def _to_version(row) -> BlueprintVersion:
    return BlueprintVersion(
        job_id=str(row[0]),
        version_no=row[1],
        payload=row[2],
        is_active=row[3],
        created_at=to_iso(row[4]),
    )


class PgJobRepository(JobRepository):
    def create_job(self, title: str) -> Job:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into jobs (id, title, status, current_version_no) "
                    "values (gen_random_uuid(), %s, 'open', null) "
                    "returning id, title, status, current_version_no, created_at",
                    (title,),
                )
                return _to_job(cur.fetchone())

    def get_job(self, job_id: str) -> Job | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, title, status, current_version_no, created_at "
                    "from jobs where id = %s",
                    (as_uuid(job_id),),
                )
                row = cur.fetchone()
        return _to_job(row) if row is not None else None

    def list_jobs(self, status: str | None = None) -> list[Job]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                if status is None:
                    cur.execute(
                        "select id, title, status, current_version_no, created_at "
                        "from jobs order by created_at"
                    )
                else:
                    cur.execute(
                        "select id, title, status, current_version_no, created_at "
                        "from jobs where status = %s order by created_at",
                        (status,),
                    )
                rows = cur.fetchall()
        return [_to_job(r) for r in rows]

    def close_job(self, job_id: str) -> Job:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "update jobs set status = 'closed' where id = %s "
                    "returning id, title, status, current_version_no, created_at",
                    (as_uuid(job_id),),
                )
                row = cur.fetchone()
        if row is None:
            raise KeyError(job_id)
        return _to_job(row)

    def set_current_version(self, job_id: str, version_no: int) -> Job:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "update jobs set current_version_no = %s where id = %s "
                    "returning id, title, status, current_version_no, created_at",
                    (version_no, as_uuid(job_id)),
                )
                row = cur.fetchone()
        if row is None:
            raise KeyError(job_id)
        return _to_job(row)


class PgBlueprintRepository(BlueprintRepository):
    def __init__(self, job_repo) -> None:
        self._job_repo = job_repo

    def create_version(self, job_id: str, payload: dict) -> BlueprintVersion:
        job_uuid = as_uuid(job_id)
        # One transaction: deactivate the current active version, compute the
        # next version_no, insert the new active version. The partial unique
        # index (one active version per job) requires deactivate+insert together.
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "update job_blueprint_versions set is_active = false "
                    "where job_id = %s and is_active",
                    (job_uuid,),
                )
                cur.execute(
                    "select coalesce(max(version_no), 0) + 1 "
                    "from job_blueprint_versions where job_id = %s",
                    (job_uuid,),
                )
                version_no = cur.fetchone()[0]
                cur.execute(
                    "insert into job_blueprint_versions "
                    "(id, job_id, version_no, payload, is_active) "
                    "values (gen_random_uuid(), %s, %s, %s, true) "
                    "returning job_id, version_no, payload, is_active, created_at",
                    (job_uuid, version_no, Json(payload)),
                )
                row = cur.fetchone()
        self._job_repo.set_current_version(job_id, version_no)
        return _to_version(row)

    def get_active_version(self, job_id: str) -> BlueprintVersion | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select job_id, version_no, payload, is_active, created_at "
                    "from job_blueprint_versions where job_id = %s and is_active",
                    (as_uuid(job_id),),
                )
                row = cur.fetchone()
        return _to_version(row) if row is not None else None

    def get_version(self, job_id: str, version_no: int) -> BlueprintVersion | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select job_id, version_no, payload, is_active, created_at "
                    "from job_blueprint_versions "
                    "where job_id = %s and version_no = %s",
                    (as_uuid(job_id), version_no),
                )
                row = cur.fetchone()
        return _to_version(row) if row is not None else None

    def list_versions(self, job_id: str) -> list[BlueprintVersion]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select job_id, version_no, payload, is_active, created_at "
                    "from job_blueprint_versions where job_id = %s "
                    "order by version_no",
                    (as_uuid(job_id),),
                )
                rows = cur.fetchall()
        return [_to_version(r) for r in rows]
