"""End-to-end continuous-session orchestration tests (SPEC 2.1, decision 11).

Drives the whole pipeline with the deterministic Fake engines: apply -> advance
(screen + start interview 1) -> answer -> advance (evaluate + start interview 2)
-> answer -> advance (evaluate + finalize + message draft). Interviews are
answered in real time, well within the 3-minute window.
"""
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.final_decision_service import final_decision_service
from app.services.interview_engine import RealCrewInterviewEngine
from app.services.interview_service import interview_service
from app.services.message_service import message_service
from app.services.orchestration_service import (
    _interview_engine,
    _screening_engine,
    orchestration_service,
)
from app.services.screening_engine import RealCrewScreeningEngine
from app.services.screening_service import REJECTED_AFTER_SCREENING

_ANSWER = "this is a fairly detailed answer with plenty of words"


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


def _apply(resume_text: str = "Python developer") -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana", email="d@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id, job_id=job.id, blueprint_version_no=active.version_no,
        status="Applied", availability=None, salary_expectation=None, note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    application_service._resumes.create(
        application_id=application.id, storage_path="mem://r", file_type="docx",
        extracted_text=resume_text,
    )
    return application.id


def _answer_all(interview_id: str) -> None:
    state = interview_service.get_current(interview_id)
    while state is not None and state["status"] == "In Progress":
        state = interview_service.submit_answer(interview_id, _ANSWER)


def _status(app_id: str) -> str:
    return application_service.get_application(app_id).status


def test_full_session_reaches_a_final_decision_with_message_draft():
    app_id = _apply()

    # Apply -> screening passes -> interview 1 starts.
    state = orchestration_service.advance(app_id)
    assert _status(app_id) == "First Interview In Progress"
    assert state["interview_id"] is not None
    _answer_all(state["interview_id"])

    # Interview 1 evaluated -> interview 2 starts.
    state = orchestration_service.advance(app_id)
    assert _status(app_id) == "Executive Interview In Progress"
    _answer_all(state["interview_id"])

    # Interview 2 evaluated -> final decision + message draft.
    orchestration_service.advance(app_id)
    decision = final_decision_service.get_final_decision(app_id)
    assert decision is not None
    assert decision.outcome == "accepted"  # all stages score >= strong
    assert _status(app_id) == "Accepted"
    message = message_service.get_message(app_id)
    assert message is not None and message.type == "accept"


def test_hard_gate_rejection_stops_before_interviews():
    app_id = _apply(resume_text="Frontend developer, HTML and CSS only")

    orchestration_service.advance(app_id)

    assert _status(app_id) == REJECTED_AFTER_SCREENING
    assert interview_service.get_by_application_and_stage(app_id, "first") is None
    assert final_decision_service.get_final_decision(app_id) is None


def test_advance_is_idempotent_while_awaiting_candidate():
    app_id = _apply()
    first = orchestration_service.advance(app_id)
    interview_id = first["interview_id"]

    # Calling advance again before the candidate answers must not skip ahead.
    again = orchestration_service.advance(app_id)

    assert again["interview_id"] == interview_id
    assert _status(app_id) == "First Interview In Progress"


def test_screening_engine_defaults_to_fake_without_llm_api_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert _screening_engine() is None


def test_screening_engine_is_real_when_llm_api_key_set(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    assert isinstance(_screening_engine(), RealCrewScreeningEngine)


def test_interview_engine_defaults_to_fake_without_llm_api_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert _interview_engine() is None


def test_interview_engine_is_real_when_llm_api_key_set(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    assert isinstance(_interview_engine(), RealCrewInterviewEngine)
