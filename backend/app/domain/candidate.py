"""Candidate intake domain dataclasses (SPEC sections 10, 11, 20).

A candidate picks exactly one job, so a candidate maps to a single
application (SPEC decision 9). There is no candidate login; the candidate's
details may be drawn from the parsed CV (SPEC decision 7). These frozen
dataclasses describe rows persisted later in Postgres; this phase keeps them
in memory.
"""
from dataclasses import dataclass

# Candidate Lifecycle statuses (SPEC appendix א', section 20), in order.
CANDIDATE_STATUSES = (
    "Applied",
    "Resume Screening In Progress",
    "Awaiting Human Review 1",
    "Rejected After Screening",
    "First Interview Pending",
    "First Interview In Progress",
    "Awaiting Human Review 2",
    "Rejected After First Interview",
    "Executive Interview Pending",
    "Executive Interview In Progress",
    "Final Decision Pending",
    "Final Human Review Pending",
    "Accepted",
    "Rejected",
    "Process Completed",
)

# A new application starts here.
APPLIED = "Applied"


@dataclass(frozen=True)
class Candidate:
    id: str
    full_name: str
    email: str
    phone: str
    created_at: str
    # How the details were supplied: 'form' (typed) or 'cv' (extracted from the
    # uploaded resume). Maps to candidates.source (migration 0002); defaults to
    # 'form' so existing constructions stay valid.
    source: str = "form"


@dataclass(frozen=True)
class Application:
    id: str
    candidate_id: str
    job_id: str
    blueprint_version_no: int
    status: str  # one of CANDIDATE_STATUSES
    availability: str | None
    salary_expectation: str | None
    note: str | None
    consent_at: str
    created_at: str


@dataclass(frozen=True)
class Resume:
    id: str
    application_id: str
    storage_path: str
    file_type: str
    extracted_text: str
    created_at: str
