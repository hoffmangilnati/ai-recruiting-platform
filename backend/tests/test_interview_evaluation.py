"""Tests for Crew #2/#3 interview evaluation (SPEC 7.3, 7.4, 7.5, appendix ב').

Uses the deterministic ``FakeInterviewEngine``. Interviews are delivered with
injected time, then evaluated. Verifies the two equal-weight agents per stage,
the shared question scored by both, per-agent partial flags, and the
Evaluation In Progress -> Evaluated transition.
"""
from datetime import datetime, timedelta, timezone

from app.domain.interview import EVALUATED, PARTIALLY_COMPLETED
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.interview_engine import FakeInterviewEngine, RealCrewInterviewEngine
from app.services.interview_evaluation_service import interview_evaluation_service
from app.services.interview_service import interview_service

T0 = datetime(2026, 6, 26, 9, 0, 0, tzinfo=timezone.utc)


def _at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def _payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": ["Python"], "nice_to_have": []},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "overall fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {"id": "f0", "stage": "first", "owner_agent": "hr", "text": "Q hr", "rubric_id": "r1"},
            {"id": "f1", "stage": "first", "owner_agent": "senior", "text": "Q senior", "rubric_id": "r1"},
            {"id": "f2", "stage": "first", "owner_agent": "shared", "text": "Q shared", "rubric_id": "r1"},
            {"id": "x0", "stage": "executive", "owner_agent": "manager", "text": "X mgr", "rubric_id": "r1"},
            {"id": "x1", "stage": "executive", "owner_agent": "executive", "text": "X exec", "rubric_id": "r1"},
            {"id": "x2", "stage": "executive", "owner_agent": "shared", "text": "X shared", "rubric_id": "r1"},
        ],
        "rubrics": [
            {"id": "r1", "name": "rubric", "min_passing_score": 3, "recommended_score": 4}
        ],
        "thresholds": {
            "pass_threshold": 3,
            "strong_threshold": 4,
            "hard_gate_blocks_interview": True,
        },
    }


def _make_application() -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana", email="d@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id,
        job_id=job.id,
        blueprint_version_no=active.version_no,
        status="First Interview Pending",
        availability=None,
        salary_expectation=None,
        note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    return application.id


def _deliver_first_all_answered(app_id: str):
    iv = interview_service.start_interview(app_id, "first", now=T0)
    interview_service.submit_answer(iv.id, "a long enough hr answer", now=_at(10))
    interview_service.submit_answer(iv.id, "a long enough senior answer", now=_at(20))
    interview_service.submit_answer(iv.id, "a long enough shared answer", now=_at(30))
    return interview_service.get_interview(iv.id)


def test_fake_engine_is_deterministic():
    interview = _deliver_first_all_answered(_make_application())
    engine = FakeInterviewEngine()

    assert engine.evaluate(interview, {}) == engine.evaluate(interview, {})


def test_first_stage_uses_hr_and_senior_agents():
    interview = _deliver_first_all_answered(_make_application())

    evaluations = interview_evaluation_service.evaluate_interview(interview.id)

    assert {e.agent_name for e in evaluations} == {"hr", "senior"}
    assert all(e.crew_name == "first_interview" for e in evaluations)
    assert interview_service.get_interview(interview.id).status == EVALUATED


def test_shared_question_scored_by_both_agents():
    interview = _deliver_first_all_answered(_make_application())

    evaluations = interview_evaluation_service.evaluate_interview(interview.id)

    for ev in evaluations:
        scored_ids = {s.blueprint_question_id for s in ev.rubric_scores}
        assert "f2" in scored_ids  # the shared question


def test_partial_is_per_agent_when_one_question_unanswered():
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)
    interview_service.submit_answer(iv.id, "hr answer here", now=_at(10))
    # Let the senior-owned question (q1) time out, then answer the shared q2.
    interview_service.timeout(iv.id, now=_at(10 + 181))
    interview_service.submit_answer(iv.id, "shared answer here", now=_at(200))
    assert interview_service.get_interview(iv.id).status == PARTIALLY_COMPLETED

    evaluations = interview_evaluation_service.evaluate_interview(iv.id)
    by_agent = {e.agent_name: e for e in evaluations}

    # HR saw q0 (answered) + q2 (answered); Senior saw q1 (No Answer) + q2.
    assert by_agent["hr"].partial is False
    assert by_agent["senior"].partial is True


def test_executive_stage_uses_manager_and_executive_agents():
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "executive", now=T0)
    interview_service.submit_answer(iv.id, "manager answer text", now=_at(10))
    interview_service.submit_answer(iv.id, "executive answer text", now=_at(20))
    interview_service.submit_answer(iv.id, "shared answer text", now=_at(30))

    evaluations = interview_evaluation_service.evaluate_interview(iv.id)

    assert {e.agent_name for e in evaluations} == {"manager", "executive"}
    assert all(e.crew_name == "executive_interview" for e in evaluations)


def test_real_engine_resolves_settings_from_args_over_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "env-key")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "99")

    engine = RealCrewInterviewEngine(api_key="explicit-key", timeout_seconds=5)

    assert engine._api_key == "explicit-key"
    assert engine._timeout_seconds == 5
