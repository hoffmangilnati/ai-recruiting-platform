"""Application service: candidate intake orchestration (SPEC 2.2, 5, 20).

``create_application`` validates the form and upload, then parses the resume
text, stores the file, and creates the Candidate + Application + Resume rows.
Parsing runs before any write, so a validation failure or an unparseable file
raises ``ApplicationError(errors)`` and persists nothing. Job and blueprint
lookups reuse the shared ``blueprint_service``
singleton so candidate intake reads the same source of truth as the admin.

A single module-level ``application_service`` singleton (wired to in-memory
repositories and local-filesystem storage) is exposed so the public/application
routes share one consistent store this phase.
"""
from datetime import datetime, timezone
from os.path import splitext

from app.domain.candidate import APPLIED, Application
from app.repositories.candidate_repository import (
    InMemoryApplicationRepository,
    InMemoryCandidateRepository,
    InMemoryResumeRepository,
)
from app.repositories.factory import (
    make_application_repo,
    make_candidate_repo,
    make_resume_repo,
)
from app.repositories.storage import LocalStorage, Storage
from app.services.blueprint_service import BlueprintService, blueprint_service
from app.services.resume_extractor import build_resume_extractor
from app.services.resume_parser import ResumeParseError, parse_resume

ALLOWED_EXTENSIONS = (".pdf", ".docx")
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB (SPEC 18: file size limit).

# Completion screen copy (SPEC 3.6): no scores/reason codes are exposed.
COMPLETED_MESSAGE = "התהליך הושלם, נחזור אליך במייל."

# Candidate Lifecycle status -> candidate screen, so the stateless frontend can
# navigate from GET /state (SPEC 13, 16). Only "Applied" is reachable this phase.
_STEP_BY_STATUS = {
    "Applied": "submitted",
    "Resume Screening In Progress": "submitted",
    "Awaiting Human Review 1": "submitted",
    "Rejected After Screening": "completed",
    "First Interview Pending": "first_interview",
    "First Interview In Progress": "first_interview",
    "Awaiting Human Review 2": "first_interview",
    "Rejected After First Interview": "completed",
    "Executive Interview Pending": "executive_interview",
    "Executive Interview In Progress": "executive_interview",
    "Final Decision Pending": "completed",
    "Final Human Review Pending": "completed",
    "Accepted": "completed",
    "Rejected": "completed",
    "Process Completed": "completed",
}

_TRUTHY = {"true", "1", "on", "yes"}

# candidates.source values (migration 0002). 'cv' = fields pre-filled from the
# uploaded resume; 'form' = typed by the candidate.
_VALID_SOURCES = {"form", "cv"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_truthy(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in _TRUTHY
    return False


def _optional(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


class ApplicationError(Exception):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("application validation failed")
        self.errors = errors


class ApplicationService:
    def __init__(
        self,
        candidate_repo: InMemoryCandidateRepository,
        application_repo: InMemoryApplicationRepository,
        resume_repo: InMemoryResumeRepository,
        storage: Storage,
        blueprints: BlueprintService,
    ) -> None:
        self._candidates = candidate_repo
        self._applications = application_repo
        self._resumes = resume_repo
        self._storage = storage
        self._blueprints = blueprints

    def create_application(
        self, form: dict, filename: str, file_bytes: bytes
    ) -> Application:
        errors = self._validate(form, filename, file_bytes)
        if errors:
            raise ApplicationError(errors)

        job_id = form["job_id"].strip()
        active = self._blueprints.get_active_blueprint(job_id)
        # Parse before any write so an unparseable file is a clean 400 with no
        # orphaned candidate/application/file (SPEC נספח ג': דחייה אם קובץ לא-תקין).
        try:
            file_type, extracted_text = parse_resume(filename, file_bytes)
        except ResumeParseError:
            raise ApplicationError(["resume file is invalid or unreadable"])
        candidate = self._candidates.create(
            full_name=form["full_name"].strip(),
            email=form["email"].strip(),
            phone=form["phone"].strip(),
            source=self._source(form.get("source")),
        )
        application = self._applications.create(
            candidate_id=candidate.id,
            job_id=job_id,
            blueprint_version_no=active.version_no,
            status=APPLIED,
            availability=_optional(form.get("availability")),
            salary_expectation=_optional(form.get("salary_expectation")),
            note=_optional(form.get("note")),
            consent_at=_now(),
        )
        ext = splitext(filename)[1].lower()
        storage_path = self._storage.save(f"{application.id}{ext}", file_bytes)
        self._resumes.create(
            application_id=application.id,
            storage_path=storage_path,
            file_type=file_type,
            extracted_text=extracted_text,
        )
        return application

    def prefill_from_resume(self, filename: str, file_bytes: bytes) -> dict:
        """Parse an uploaded resume and extract fields to pre-fill the form.

        Backs ``POST /api/resumes/prefill`` (the dashboard "quick path"). Does
        NOT write anything: no candidate/application/file is created. Raises
        ``ApplicationError`` for an invalid/oversized/unreadable file so the
        frontend can surface the same errors it would get at submission.
        """
        errors = self._validate_file(filename, file_bytes)
        if errors:
            raise ApplicationError(errors)
        try:
            _file_type, extracted_text = parse_resume(filename, file_bytes)
        except ResumeParseError:
            raise ApplicationError(["resume file is invalid or unreadable"])
        fields = build_resume_extractor().extract(extracted_text)
        return {"fields": fields, "parse_ok": bool(extracted_text.strip())}

    def get_application(self, application_id: str) -> Application | None:
        return self._applications.get(application_id)

    def list_all_applications(self) -> list[Application]:
        # Backs the admin Candidate List (SPEC 4.5); works across repo backends.
        return self._applications.list_all()

    def set_status(self, application_id: str, status: str) -> Application | None:
        # Used by the pipeline (screening / interview / final decision) to drive
        # the Candidate Lifecycle (SPEC appendix א'); intake never calls this.
        return self._applications.set_status(application_id, status)

    def get_state(self, application_id: str) -> dict | None:
        application = self._applications.get(application_id)
        if application is None:
            return None
        return {
            "status": application.status,
            "job_title": self._job_title(application.job_id),
            "current_step": _STEP_BY_STATUS.get(application.status, "submitted"),
        }

    def get_completed(self, application_id: str) -> dict | None:
        application = self._applications.get(application_id)
        if application is None:
            return None
        return {
            "status": application.status,
            "job_title": self._job_title(application.job_id),
            "message": COMPLETED_MESSAGE,
        }

    def _job_title(self, job_id: str) -> str | None:
        job = self._blueprints.get_job(job_id)
        return job.title if job is not None else None

    @staticmethod
    def _source(value: object) -> str:
        if isinstance(value, str) and value.strip().lower() in _VALID_SOURCES:
            return value.strip().lower()
        return "form"

    @staticmethod
    def _validate_file(filename: str, file_bytes: bytes) -> list[str]:
        # File-only checks, shared by full submission and resume prefill.
        errors: list[str] = []
        if splitext(filename or "")[1].lower() not in ALLOWED_EXTENSIONS:
            errors.append("resume must be a .pdf or .docx file")
        if len(file_bytes) > MAX_FILE_SIZE_BYTES:
            errors.append("resume must be at most 5 MB")
        return errors

    def _validate(self, form: dict, filename: str, file_bytes: bytes) -> list[str]:
        errors: list[str] = []
        if not _is_truthy(form.get("consent")):
            errors.append("consent is required")
        errors += self._validate_file(filename, file_bytes)
        for field in ("full_name", "email", "phone"):
            value = form.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{field} is required")
        errors += self._validate_job(form.get("job_id"))
        return errors

    def _validate_job(self, job_id: object) -> list[str]:
        if not isinstance(job_id, str) or not job_id.strip():
            return ["job_id is required"]
        job = self._blueprints.get_job(job_id.strip())
        if job is None:
            return ["job not found"]
        errors: list[str] = []
        if job.status != "open":
            errors.append("job is not open")
        if self._blueprints.get_active_blueprint(job_id.strip()) is None:
            errors.append("job has no active blueprint")
        return errors


# Shared module-level singleton. Repos come from the factory (Postgres when
# DATABASE_URL is set, otherwise in-memory). Resume files still use local
# filesystem storage this phase (Supabase Storage is a later step).
application_service = ApplicationService(
    make_candidate_repo(),
    make_application_repo(),
    make_resume_repo(),
    LocalStorage(),
    blueprint_service,
)
