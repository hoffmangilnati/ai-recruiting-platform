"""Repository factory: in-memory by default, Postgres when configured.

Every service builds its repositories through these helpers instead of
instantiating concrete classes, so the whole persistence layer swaps based on
``DATABASE_URL`` (via ``app.db.connection.is_configured``). The Postgres classes
are imported lazily inside each branch, so importing this module never requires
psycopg, and the test suite (which leaves DATABASE_URL unset) always gets the
in-memory repositories.
"""
from app.db import connection


def _postgres() -> bool:
    return connection.is_configured()


# --- jobs + blueprints ---

def make_job_repo():
    if _postgres():
        from app.repositories.postgres.pg_blueprint import PgJobRepository

        return PgJobRepository()
    from app.repositories.blueprint_repository import InMemoryJobRepository

    return InMemoryJobRepository()


def make_blueprint_repo(job_repo):
    if _postgres():
        from app.repositories.postgres.pg_blueprint import PgBlueprintRepository

        return PgBlueprintRepository(job_repo)
    from app.repositories.blueprint_repository import InMemoryBlueprintRepository

    return InMemoryBlueprintRepository(job_repo)


# --- candidates / applications / resumes ---

def make_candidate_repo():
    if _postgres():
        from app.repositories.postgres.pg_candidate import PgCandidateRepository

        return PgCandidateRepository()
    from app.repositories.candidate_repository import InMemoryCandidateRepository

    return InMemoryCandidateRepository()


def make_application_repo():
    if _postgres():
        from app.repositories.postgres.pg_candidate import PgApplicationRepository

        return PgApplicationRepository()
    from app.repositories.candidate_repository import InMemoryApplicationRepository

    return InMemoryApplicationRepository()


def make_resume_repo():
    if _postgres():
        from app.repositories.postgres.pg_candidate import PgResumeRepository

        return PgResumeRepository()
    from app.repositories.candidate_repository import InMemoryResumeRepository

    return InMemoryResumeRepository()


# --- screening ---

def make_screening_repo():
    if _postgres():
        from app.repositories.postgres.pg_screening import PgScreeningRepository

        return PgScreeningRepository()
    from app.repositories.screening_repository import InMemoryScreeningRepository

    return InMemoryScreeningRepository()


# --- interviews + evaluations ---

def make_interview_repo():
    if _postgres():
        from app.repositories.postgres.pg_interview import PgInterviewRepository

        return PgInterviewRepository()
    from app.repositories.interview_repository import InMemoryInterviewRepository

    return InMemoryInterviewRepository()


def make_evaluation_repo():
    if _postgres():
        from app.repositories.postgres.pg_interview import PgEvaluationRepository

        return PgEvaluationRepository()
    from app.repositories.interview_repository import InMemoryEvaluationRepository

    return InMemoryEvaluationRepository()


# --- final / human decisions ---

def make_final_decision_repo():
    if _postgres():
        from app.repositories.postgres.pg_decision import PgFinalDecisionRepository

        return PgFinalDecisionRepository()
    from app.repositories.decision_repository import InMemoryFinalDecisionRepository

    return InMemoryFinalDecisionRepository()


def make_human_decision_repo():
    if _postgres():
        from app.repositories.postgres.pg_decision import PgHumanDecisionRepository

        return PgHumanDecisionRepository()
    from app.repositories.decision_repository import InMemoryHumanDecisionRepository

    return InMemoryHumanDecisionRepository()


# --- messages ---

def make_message_repo():
    if _postgres():
        from app.repositories.postgres.pg_message import PgMessageRepository

        return PgMessageRepository()
    from app.repositories.message_repository import InMemoryMessageRepository

    return InMemoryMessageRepository()


# --- audit ---

def make_audit_repo():
    if _postgres():
        from app.repositories.postgres.pg_audit import PgAuditRepository

        return PgAuditRepository()
    from app.repositories.audit_repository import InMemoryAuditRepository

    return InMemoryAuditRepository()


def make_system_event_repo():
    if _postgres():
        from app.repositories.postgres.pg_audit import PgSystemEventRepository

        return PgSystemEventRepository()
    from app.repositories.audit_repository import InMemorySystemEventRepository

    return InMemorySystemEventRepository()
