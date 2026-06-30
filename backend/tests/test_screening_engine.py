"""Tests for the LLM seam: shared context + screening engine (SPEC 6, 7.1, 7.2).

The deterministic ``FakeScreeningEngine`` is the default used here; the real
CrewAI engine is never exercised (no crewai/anthropic installed this phase).
"""
from app.domain.screening import (
    RECOMMEND_CONTINUE,
    RECOMMEND_REJECT,
    SCORE_MAX,
    SCORE_MIN,
    AgentScreening,
)
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.screening_engine import FakeScreeningEngine, RealCrewScreeningEngine
from app.services.shared_context import build_shared_context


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


def _make_application(must_have: list[str], resume_text: str):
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
    return application


def test_build_shared_context_assembles_resume_candidate_job_blueprint():
    application = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Senior engineer skilled in Python and Flask.",
    )

    ctx = build_shared_context(application)

    assert ctx["resume_text"] == "Senior engineer skilled in Python and Flask."
    assert ctx["candidate"] == {
        "name": "Dana Cohen",
        "email": "dana@example.com",
        "phone": "0500000000",
    }
    assert ctx["job"]["title"] == "Backend Engineer"
    assert ctx["job"]["description"] == "Build APIs"
    assert ctx["must_have"] == ["Python", "Flask"]
    assert ctx["nice_to_have"] == ["Docker"]
    assert ctx["criteria"] == [
        {"name": "fit", "description": "overall fit", "weight": 100}
    ]
    assert ctx["rubrics"][0]["id"] == "r1"
    assert ctx["blueprint"]["version_no"] == application.blueprint_version_no


def test_fake_engine_is_deterministic():
    application = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Senior engineer skilled in Python and Flask.",
    )
    ctx = build_shared_context(application)
    engine = FakeScreeningEngine()

    first = engine.screen(ctx)
    second = engine.screen(ctx)

    assert first == second
    hr, senior = first
    assert isinstance(hr, AgentScreening) and isinstance(senior, AgentScreening)
    assert hr.agent == "hr"
    assert senior.agent == "senior"


def test_fake_engine_full_coverage_continues_with_no_missing():
    application = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Built services in Python with Flask for years.",
    )
    ctx = build_shared_context(application)

    hr, senior = FakeScreeningEngine().screen(ctx)

    assert hr.missing_must == []
    assert senior.missing_must == []
    assert hr.recommendation == RECOMMEND_CONTINUE
    assert senior.recommendation == RECOMMEND_CONTINUE
    assert SCORE_MIN <= hr.score <= SCORE_MAX


def test_fake_engine_missing_must_have_is_reported():
    application = _make_application(
        must_have=["Python", "Kubernetes"],
        resume_text="Worked only with Python; no orchestration experience.",
    )
    ctx = build_shared_context(application)

    hr, senior = FakeScreeningEngine().screen(ctx)

    assert hr.missing_must == ["Kubernetes"]
    assert senior.missing_must == ["Kubernetes"]
    assert "MUST_HAVE_GAP" in hr.reason_codes


def test_fake_engine_no_must_have_found_rejects():
    application = _make_application(
        must_have=["Rust", "Go", "Kafka", "Kubernetes"],
        resume_text="Frontend developer focused on HTML and CSS.",
    )
    ctx = build_shared_context(application)

    hr, senior = FakeScreeningEngine().screen(ctx)

    assert hr.missing_must  # non-empty
    assert hr.recommendation == RECOMMEND_REJECT
    assert senior.recommendation == RECOMMEND_REJECT


def test_real_engine_resolves_settings_from_args_over_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "env-key")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "99")

    engine = RealCrewScreeningEngine(api_key="explicit-key", timeout_seconds=5)

    assert engine._api_key == "explicit-key"
    assert engine._timeout_seconds == 5
