"""Live-DB integration check for the Postgres repositories.

Loads backend/.env (so DATABASE_URL is set BEFORE the services import and build
their Postgres-backed singletons), runs the full continuous-session pipeline
against the live Supabase database, asserts the key persisted artifacts, then
deletes the rows it created to leave the database clean.

    python backend/db/verify_pipeline.py

Exits non-zero on any failure.
"""
import sys
from pathlib import Path

from dotenv import load_dotenv

_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_BACKEND))  # make the `app` package importable
load_dotenv(_BACKEND / ".env")

# Imported AFTER load_dotenv so the factory builds Postgres repos.
from app.db import connection  # noqa: E402
from app.services.application_service import application_service  # noqa: E402
from app.services.blueprint_service import blueprint_service  # noqa: E402
from app.services.final_decision_service import final_decision_service  # noqa: E402
from app.services.interview_service import interview_service  # noqa: E402
from app.services.message_service import message_service  # noqa: E402
from app.services.orchestration_service import orchestration_service  # noqa: E402
from app.services.screening_service import screening_service  # noqa: E402

ANSWER = "this is a fairly detailed answer with plenty of words"


def _payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": ["Python"], "nice_to_have": []},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {"id": "f0", "stage": "first", "owner_agent": "shared", "text": "Q1", "rubric_id": "r1"},
            {"id": "x0", "stage": "executive", "owner_agent": "shared", "text": "X1", "rubric_id": "r1"},
        ],
        "rubrics": [{"id": "r1", "name": "r", "min_passing_score": 3, "recommended_score": 4}],
        "thresholds": {"pass_threshold": 3.0, "strong_threshold": 4.0, "hard_gate_blocks_interview": True},
    }


def _answer_all(interview_id: str) -> None:
    state = interview_service.get_current(interview_id)
    while state is not None and state["status"] == "In Progress":
        state = interview_service.submit_answer(interview_id, ANSWER)


# Deletes in FK-safe order. Deleting `applications` cascades most child rows
# (resumes, screening_reports, interviews + their children, agent_evaluations +
# rubric_scores, final_decisions, human_decisions, candidate_messages,
# audit_logs) via their `on delete cascade` FKs; the rest have no cascade from
# applications/jobs, so they're listed explicitly. Uses DELETE (not TRUNCATE):
# the app_backend role (P7, db/migrations/0006_app_role_and_rls.sql) only has
# DML grants, not the separate TRUNCATE privilege, matching what the running
# app actually needs.
_CLEAN_ORDER = ["applications", "reason_codes", "jobs", "candidates", "admins", "system_events"]


def _delete_all() -> None:
    with connection.get_connection() as conn:
        with conn.cursor() as cur:
            for table in _CLEAN_ORDER:
                cur.execute(f'DELETE FROM public."{table}"')


def main() -> int:
    if not connection.is_configured():
        print("DATABASE_URL not set — nothing to verify")
        return 1

    # Blueprint source of truth.
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    assert active is not None and active.version_no == 1, "blueprint roundtrip"
    assert blueprint_service.get_job(job.id) is not None, "job roundtrip"

    # Candidate + application + resume.
    candidate = application_service._candidates.create(
        full_name="Dana Cohen", email="dana@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id, job_id=job.id, blueprint_version_no=active.version_no,
        status="Applied", availability=None, salary_expectation=None, note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    application_service._resumes.create(
        application_id=application.id, storage_path="mem://r", file_type="docx",
        extracted_text="Python developer",
    )
    assert application_service.get_application(application.id) is not None, "application roundtrip"

    # Continuous session.
    state = orchestration_service.advance(application.id)
    assert state["interview_id"], "interview 1 started"
    _answer_all(state["interview_id"])
    state = orchestration_service.advance(application.id)
    assert state["interview_id"], "interview 2 started"
    _answer_all(state["interview_id"])
    orchestration_service.advance(application.id)

    # Persisted artifacts.
    report = screening_service.get_report(application.id)
    assert report is not None and report.hr.agent == "hr", "screening report roundtrip"
    decision = final_decision_service.get_final_decision(application.id)
    assert decision is not None, "final decision roundtrip"
    final_status = application_service.get_application(application.id).status
    message = message_service.get_message(application.id)
    print(f"  screening total={report.total_score} rec={report.recommendation}")
    print(f"  final outcome={decision.outcome} score={decision.final_score} status={final_status}")
    print(f"  message={'draft' if message else 'none'} ({message.type if message else '-'})")

    _delete_all()
    print("PIPELINE OK — Postgres repositories verified end-to-end; DB left clean.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
