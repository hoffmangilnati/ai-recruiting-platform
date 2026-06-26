"""Blueprint service: orchestrates validation and repositories (SPEC 8).

``create_blueprint_version`` validates the payload first and raises
``ValidationError`` when invalid; nothing is persisted on failure.

A single module-level ``blueprint_service`` singleton (wired to in-memory
repositories) is exposed so the admin route blueprints share one consistent
store of jobs and blueprint versions this phase.
"""
from app.domain.validation import validate_blueprint
from app.repositories.blueprint_repository import (
    BlueprintRepository,
    BlueprintVersion,
    Job,
    JobRepository,
)
from app.repositories.factory import make_blueprint_repo, make_job_repo


class ValidationError(Exception):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("blueprint validation failed")
        self.errors = errors


class BlueprintService:
    def __init__(
        self, job_repo: JobRepository, blueprint_repo: BlueprintRepository
    ) -> None:
        self._jobs = job_repo
        self._blueprints = blueprint_repo

    def create_job(self, title: str) -> Job:
        return self._jobs.create_job(title)

    def list_jobs(self, status: str | None = None) -> list[Job]:
        return self._jobs.list_jobs(status)

    def get_job(self, job_id: str) -> Job | None:
        return self._jobs.get_job(job_id)

    def close_job(self, job_id: str) -> Job:
        return self._jobs.close_job(job_id)

    def create_blueprint_version(self, job_id: str, payload: dict) -> BlueprintVersion:
        errors = validate_blueprint(payload)
        if errors:
            raise ValidationError(errors)
        return self._blueprints.create_version(job_id, payload)

    def get_active_blueprint(self, job_id: str) -> BlueprintVersion | None:
        return self._blueprints.get_active_version(job_id)

    def list_versions(self, job_id: str) -> list[BlueprintVersion]:
        return self._blueprints.list_versions(job_id)

    def get_version(self, job_id: str, version_no: int) -> BlueprintVersion | None:
        return self._blueprints.get_version(job_id, version_no)


# Shared module-level singleton. The factory returns Postgres-backed repos when
# DATABASE_URL is set, otherwise in-memory (the default; used by the test suite).
_job_repo = make_job_repo()
_blueprint_repo = make_blueprint_repo(_job_repo)
blueprint_service = BlueprintService(_job_repo, _blueprint_repo)
