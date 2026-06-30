"""Tests for the screening service orchestration (SPEC 7.2, 7.6, נספח א').

``run_screening`` builds the shared context, runs the two equal-weight agents
through the deterministic ``FakeScreeningEngine``, aggregates them, persists a
``ScreeningReport`` and drives the Candidate Lifecycle status. The module-level
singletons are not reset between tests, so each test builds its own job and
application with unique ids and asserts only on those.
"""
import pytest

from app.domain.screening import RECOMMEND_CONTINUE, RECOMMEND_REJECT
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.screening_engine import ScreeningEngine
from app.services.screening_service import (
    AWAITING_HUMAN_REVIEW_1,
    REJECTED_AFTER_SCREENING,
    ScreeningError,
    screening_service,
)


class _FailingEngine(ScreeningEngine):
    def screen(self, shared_context):
        raise RuntimeError("LLM call failed")


def _payload(must_have: list[str]) -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": must_have, "nice_to_have": ["Docker"]},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "overall fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {
                "id": "q1",
                "stage": "first",
                "owner_agent": "shared",
                "text": "Tell me about a project you led.",
                "rubric_id": "r1",
            },
            {
                "id": "q2",
                "stage": "executive",
                "owner_agent": "shared",
                "text": "Describe your strategic vision.",
                "rubric_id": "r1",
            },
        ],
        "rubrics": [
            {
                "id": "r1",
                "name": "Project rubric",
                "min_passing_score": 3,
                "recommended_score": 4,
            }
        ],
        "thresholds": {
            "pass_threshold": 3,
            "strong_threshold": 4,
            "hard_gate_blocks_interview": True,
        },
    }


def _make_application(must_have: list[str], resume_text: str) -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload(must_have))
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana Cohen", email="dana@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id,
        job_id=job.id,
        blueprint_version_no=active.version_no,
        status="Applied",
        availability=None,
        salary_expectation=None,
        note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    application_service._resumes.create(
        application_id=application.id,
        storage_path="mem://resume",
        file_type="docx",
        extracted_text=resume_text,
    )
    return application.id


def _status(application_id: str) -> str:
    return application_service._applications.get(application_id).status


def test_run_screening_full_coverage_awaits_human_review():
    application_id = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Senior engineer skilled in Python and Flask.",
    )

    report = screening_service.run_screening(application_id)

    assert report.recommendation == RECOMMEND_CONTINUE
    assert report.hr.agent == "hr" and report.senior.agent == "senior"
    assert report.total_score == (report.hr.score + report.senior.score) / 2
    # A positive AI recommendation never auto-promotes — a human reviews first.
    assert _status(application_id) == AWAITING_HUMAN_REVIEW_1


def test_run_screening_hard_gate_rejects_before_interview():
    application_id = _make_application(
        must_have=["Python", "Kubernetes"],
        resume_text="Worked only with Python; no orchestration experience.",
    )

    report = screening_service.run_screening(application_id)

    assert report.recommendation == RECOMMEND_REJECT
    assert _status(application_id) == REJECTED_AFTER_SCREENING


def test_run_screening_confidence_is_inter_agent_agreement():
    application_id = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Senior engineer skilled in Python and Flask.",
    )

    report = screening_service.run_screening(application_id)

    # Both agents see identical full coverage, so they fully agree.
    assert report.confidence == 1.0


def test_run_screening_unknown_application_raises():
    with pytest.raises(ScreeningError):
        screening_service.run_screening("does-not-exist")


def test_run_screening_restores_status_when_engine_fails():
    application_id = _make_application(
        must_have=["Python"], resume_text="Python everywhere."
    )

    with pytest.raises(RuntimeError, match="LLM call failed"):
        screening_service.run_screening(application_id, engine=_FailingEngine())

    # Not stranded in "Resume Screening In Progress" — the next advance() can retry.
    assert _status(application_id) == "Applied"
    assert screening_service.get_report(application_id) is None


def test_get_report_returns_saved_report_and_none_when_absent():
    application_id = _make_application(
        must_have=["Python"], resume_text="Python everywhere."
    )
    assert screening_service.get_report(application_id) is None

    saved = screening_service.run_screening(application_id)
    fetched = screening_service.get_report(application_id)

    assert fetched is not None
    assert fetched.application_id == application_id
    assert fetched.total_score == saved.total_score
