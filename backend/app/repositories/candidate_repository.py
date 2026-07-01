"""In-memory repositories for candidate intake (SPEC 10, 11, 20).

This phase is in-memory only; the Supabase/Postgres implementation is a later
phase. Domain rows are frozen dataclasses and are stored and returned as deep
copies so callers can never alter persisted state.
"""
import copy
import uuid
from dataclasses import replace
from datetime import datetime, timezone

from app.domain.candidate import Application, Candidate, Resume


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


class InMemoryCandidateRepository:
    def __init__(self) -> None:
        self._candidates: dict[str, Candidate] = {}

    def create(
        self, full_name: str, email: str, phone: str, source: str = "form"
    ) -> Candidate:
        candidate = Candidate(
            id=_new_id(),
            full_name=full_name,
            email=email,
            phone=phone,
            created_at=_now(),
            source=source,
        )
        self._candidates[candidate.id] = candidate
        return copy.deepcopy(candidate)

    def get(self, candidate_id: str) -> Candidate | None:
        candidate = self._candidates.get(candidate_id)
        return copy.deepcopy(candidate) if candidate is not None else None


class InMemoryApplicationRepository:
    def __init__(self) -> None:
        self._applications: dict[str, Application] = {}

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
        application = Application(
            id=_new_id(),
            candidate_id=candidate_id,
            job_id=job_id,
            blueprint_version_no=blueprint_version_no,
            status=status,
            availability=availability,
            salary_expectation=salary_expectation,
            note=note,
            consent_at=consent_at,
            created_at=_now(),
        )
        self._applications[application.id] = application
        return copy.deepcopy(application)

    def get(self, application_id: str) -> Application | None:
        application = self._applications.get(application_id)
        return copy.deepcopy(application) if application is not None else None

    def set_status(self, application_id: str, status: str) -> Application | None:
        # Immutable status transition: replace the stored frozen Application.
        application = self._applications.get(application_id)
        if application is None:
            return None
        updated = replace(application, status=status)
        self._applications[application_id] = updated
        return copy.deepcopy(updated)

    def list_by_job(self, job_id: str) -> list[Application]:
        return [
            copy.deepcopy(a)
            for a in self._applications.values()
            if a.job_id == job_id
        ]

    def list_all(self) -> list[Application]:
        return [copy.deepcopy(a) for a in self._applications.values()]


class InMemoryResumeRepository:
    def __init__(self) -> None:
        self._resumes: dict[str, Resume] = {}

    def create(
        self,
        application_id: str,
        storage_path: str,
        file_type: str,
        extracted_text: str,
    ) -> Resume:
        resume = Resume(
            id=_new_id(),
            application_id=application_id,
            storage_path=storage_path,
            file_type=file_type,
            extracted_text=extracted_text,
            created_at=_now(),
        )
        self._resumes[resume.id] = resume
        return copy.deepcopy(resume)

    def get(self, resume_id: str) -> Resume | None:
        resume = self._resumes.get(resume_id)
        return copy.deepcopy(resume) if resume is not None else None

    def list_by_application(self, application_id: str) -> list[Resume]:
        return [
            copy.deepcopy(r)
            for r in self._resumes.values()
            if r.application_id == application_id
        ]
