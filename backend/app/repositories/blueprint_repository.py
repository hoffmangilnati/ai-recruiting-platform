"""In-memory repositories for jobs and blueprint versions (SPEC 8, 11).

This phase is in-memory only; the Supabase/Postgres implementation is a later
phase. Frozen blueprint versions are never mutated: payloads are stored and
returned as deep copies so callers cannot alter persisted state, and updates
produce new dataclass instances rather than mutating existing ones.
"""
import copy
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True)
class Job:
    id: str
    title: str
    status: str  # "open" | "closed"
    current_version_no: int | None
    created_at: str


@dataclass(frozen=True)
class BlueprintVersion:
    job_id: str
    version_no: int
    payload: dict
    is_active: bool
    created_at: str


class JobRepository(ABC):
    @abstractmethod
    def create_job(self, title: str) -> Job: ...

    @abstractmethod
    def get_job(self, job_id: str) -> Job | None: ...

    @abstractmethod
    def list_jobs(self, status: str | None = None) -> list[Job]: ...

    @abstractmethod
    def close_job(self, job_id: str) -> Job: ...


class BlueprintRepository(ABC):
    @abstractmethod
    def create_version(self, job_id: str, payload: dict) -> BlueprintVersion: ...

    @abstractmethod
    def get_active_version(self, job_id: str) -> BlueprintVersion | None: ...

    @abstractmethod
    def get_version(self, job_id: str, version_no: int) -> BlueprintVersion | None: ...

    @abstractmethod
    def list_versions(self, job_id: str) -> list[BlueprintVersion]: ...


class InMemoryJobRepository(JobRepository):
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    def create_job(self, title: str) -> Job:
        job = Job(
            id=_new_id(),
            title=title,
            status="open",
            current_version_no=None,
            created_at=_now(),
        )
        self._jobs[job.id] = job
        return job

    def get_job(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def list_jobs(self, status: str | None = None) -> list[Job]:
        jobs = list(self._jobs.values())
        if status is not None:
            jobs = [j for j in jobs if j.status == status]
        return jobs

    def close_job(self, job_id: str) -> Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(job_id)
        closed = replace(job, status="closed")
        self._jobs[job_id] = closed
        return closed

    def set_current_version(self, job_id: str, version_no: int) -> Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(job_id)
        updated = replace(job, current_version_no=version_no)
        self._jobs[job_id] = updated
        return updated


class InMemoryBlueprintRepository(BlueprintRepository):
    def __init__(self, job_repo: InMemoryJobRepository) -> None:
        self._job_repo = job_repo
        self._versions: dict[str, list[BlueprintVersion]] = {}

    def create_version(self, job_id: str, payload: dict) -> BlueprintVersion:
        existing = self._versions.get(job_id, [])
        deactivated = [
            replace(v, is_active=False) if v.is_active else v for v in existing
        ]
        version_no = len(existing) + 1
        version = BlueprintVersion(
            job_id=job_id,
            version_no=version_no,
            payload=copy.deepcopy(payload),
            is_active=True,
            created_at=_now(),
        )
        self._versions[job_id] = [*deactivated, version]
        self._job_repo.set_current_version(job_id, version_no)
        return self._copy(version)

    def get_active_version(self, job_id: str) -> BlueprintVersion | None:
        for v in self._versions.get(job_id, []):
            if v.is_active:
                return self._copy(v)
        return None

    def get_version(self, job_id: str, version_no: int) -> BlueprintVersion | None:
        for v in self._versions.get(job_id, []):
            if v.version_no == version_no:
                return self._copy(v)
        return None

    def list_versions(self, job_id: str) -> list[BlueprintVersion]:
        return [self._copy(v) for v in self._versions.get(job_id, [])]

    @staticmethod
    def _copy(version: BlueprintVersion) -> BlueprintVersion:
        return replace(version, payload=copy.deepcopy(version.payload))
