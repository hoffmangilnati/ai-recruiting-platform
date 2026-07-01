"""Postgres-backed candidate intake repositories (SPEC 10, 11, 20).

Mirrors the in-memory ``InMemoryCandidateRepository`` /
``InMemoryApplicationRepository`` / ``InMemoryResumeRepository`` in
``app/repositories/candidate_repository.py``: same public methods, returning the
same frozen ``Candidate`` / ``Application`` / ``Resume`` dataclasses. Tables:
``candidates``, ``applications``, ``resumes``.
"""
from app.db.connection import get_connection
from app.domain.candidate import Application, Candidate, Resume
from app.repositories.postgres.base import as_uuid, to_iso

# applications.current_score has no dataclass field and is ignored on read.
_APP_COLS = (
    "id, candidate_id, job_id, blueprint_version_no, status, "
    "availability, salary_expectation, note, consent_at, created_at"
)


def _to_candidate(row) -> Candidate:
    return Candidate(
        id=str(row[0]),
        full_name=row[1],
        email=row[2],
        phone=row[3],
        created_at=to_iso(row[4]),
        source=row[5] if row[5] is not None else "form",
    )


def _to_application(row) -> Application:
    return Application(
        id=str(row[0]),
        candidate_id=str(row[1]) if row[1] is not None else None,
        job_id=str(row[2]) if row[2] is not None else None,
        blueprint_version_no=row[3],
        status=row[4],
        availability=row[5],
        salary_expectation=row[6],
        note=row[7],
        consent_at=to_iso(row[8]),
        created_at=to_iso(row[9]),
    )


def _to_resume(row) -> Resume:
    return Resume(
        id=str(row[0]),
        application_id=str(row[1]) if row[1] is not None else None,
        storage_path=row[2],
        file_type=row[3],
        extracted_text=row[4],
        created_at=to_iso(row[5]),
    )


class PgCandidateRepository:
    def create(
        self, full_name: str, email: str, phone: str, source: str = "form"
    ) -> Candidate:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into candidates (full_name, email, phone, source) "
                    "values (%s, %s, %s, %s) "
                    "returning id, full_name, email, phone, created_at, source",
                    (full_name, email, phone, source),
                )
                return _to_candidate(cur.fetchone())

    def get(self, candidate_id: str) -> Candidate | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, full_name, email, phone, created_at, source "
                    "from candidates where id = %s",
                    (as_uuid(candidate_id),),
                )
                row = cur.fetchone()
        return _to_candidate(row) if row is not None else None


class PgApplicationRepository:
    def create(
        self,
        candidate_id: str,
        job_id: str,
        blueprint_version_no: int,
        status: str,
        availability: str | None,
        salary_expectation: str | None,
        note: str | None,
        consent_at: str,
    ) -> Application:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into applications "
                    "(id, candidate_id, job_id, blueprint_version_no, status, "
                    "availability, salary_expectation, note, consent_at) "
                    "values (gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, "
                    "%s::timestamptz) "
                    "returning id, candidate_id, job_id, blueprint_version_no, "
                    "status, availability, salary_expectation, note, consent_at, "
                    "created_at",
                    (
                        as_uuid(candidate_id),
                        as_uuid(job_id),
                        blueprint_version_no,
                        status,
                        availability,
                        salary_expectation,
                        note,
                        consent_at,
                    ),
                )
                return _to_application(cur.fetchone())

    def get(self, application_id: str) -> Application | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, candidate_id, job_id, blueprint_version_no, "
                    "status, availability, salary_expectation, note, consent_at, "
                    "created_at from applications where id = %s",
                    (as_uuid(application_id),),
                )
                row = cur.fetchone()
        return _to_application(row) if row is not None else None

    def set_status(self, application_id: str, status: str) -> Application | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "update applications set status = %s where id = %s "
                    "returning id, candidate_id, job_id, blueprint_version_no, "
                    "status, availability, salary_expectation, note, consent_at, "
                    "created_at",
                    (status, as_uuid(application_id)),
                )
                row = cur.fetchone()
        return _to_application(row) if row is not None else None

    def list_by_job(self, job_id: str) -> list[Application]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, candidate_id, job_id, blueprint_version_no, "
                    "status, availability, salary_expectation, note, consent_at, "
                    "created_at from applications where job_id = %s "
                    "order by created_at",
                    (as_uuid(job_id),),
                )
                rows = cur.fetchall()
        return [_to_application(r) for r in rows]

    def list_all(self) -> list[Application]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, candidate_id, job_id, blueprint_version_no, "
                    "status, availability, salary_expectation, note, consent_at, "
                    "created_at from applications order by created_at"
                )
                rows = cur.fetchall()
        return [_to_application(r) for r in rows]


class PgResumeRepository:
    def create(
        self,
        application_id: str,
        storage_path: str,
        file_type: str,
        extracted_text: str,
    ) -> Resume:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into resumes "
                    "(id, application_id, storage_path, file_type, extracted_text) "
                    "values (gen_random_uuid(), %s, %s, %s, %s) "
                    "returning id, application_id, storage_path, file_type, "
                    "extracted_text, created_at",
                    (as_uuid(application_id), storage_path, file_type, extracted_text),
                )
                return _to_resume(cur.fetchone())

    def get(self, resume_id: str) -> Resume | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, application_id, storage_path, file_type, "
                    "extracted_text, created_at from resumes where id = %s",
                    (as_uuid(resume_id),),
                )
                row = cur.fetchone()
        return _to_resume(row) if row is not None else None

    def list_by_application(self, application_id: str) -> list[Resume]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, application_id, storage_path, file_type, "
                    "extracted_text, created_at from resumes "
                    "where application_id = %s order by created_at",
                    (as_uuid(application_id),),
                )
                rows = cur.fetchall()
        return [_to_resume(r) for r in rows]
