"""Tests for the candidate interview API (SPEC 12, 16).

Wiring + happy-path over real time (sub-second), so answers land inside the
3-minute window. The timer edge cases (timeout, late answer, refresh catch-up)
are covered deterministically in test_interview_service.py with injected time.
"""
import pytest

from app import create_app
from app.domain.interview import COMPLETED, IN_PROGRESS
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.interview_service import interview_service


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def _payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": ["Python"], "nice_to_have": []},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "overall fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {"id": "f0", "stage": "first", "owner_agent": "hr", "text": "Q1", "rubric_id": "r1"},
            {"id": "f1", "stage": "first", "owner_agent": "shared", "text": "Q2", "rubric_id": "r1"},
            {"id": "x0", "stage": "executive", "owner_agent": "shared", "text": "X1", "rubric_id": "r1"},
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


def _start_interview() -> str:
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
    return interview_service.start_interview(application.id, "first").id


def test_next_question_returns_current(client):
    interview_id = _start_interview()

    resp = client.get(f"/api/interviews/{interview_id}/next-question")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == IN_PROGRESS
    assert body["question_number"] == 1
    assert body["total_questions"] == 2
    assert body["text"] == "Q1"
    assert 0 < body["remaining_seconds"] <= 180


def test_submit_answer_advances(client):
    interview_id = _start_interview()

    resp = client.post(
        f"/api/interviews/{interview_id}/answers", json={"answer_text": "my answer"}
    )

    assert resp.status_code == 200
    assert resp.get_json()["question_number"] == 2


def test_answering_all_completes(client):
    interview_id = _start_interview()
    client.post(f"/api/interviews/{interview_id}/answers", json={"answer_text": "a1"})
    resp = client.post(
        f"/api/interviews/{interview_id}/answers", json={"answer_text": "a2"}
    )
    assert resp.status_code == 200
    assert resp.get_json()["status"] == COMPLETED


def test_timeout_within_window_is_noop(client):
    interview_id = _start_interview()

    resp = client.post(f"/api/interviews/{interview_id}/timeout")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == IN_PROGRESS
    assert body["question_number"] == 1


def test_next_question_missing_interview_returns_404(client):
    resp = client.get("/api/interviews/missing/next-question")
    assert resp.status_code == 404


def test_submit_answer_missing_interview_returns_404(client):
    resp = client.post("/api/interviews/missing/answers", json={"answer_text": "x"})
    assert resp.status_code == 404


def test_transcript_returns_served_questions_only(client):
    interview_id = _start_interview()

    resp = client.get(f"/api/interviews/{interview_id}/transcript")

    assert resp.status_code == 200
    body = resp.get_json()["transcript"]
    assert len(body) == 1
    assert body[0]["question"] == "Q1"
    assert body[0]["answer"] is None
    assert body[0]["answered"] is False


def test_transcript_includes_answered_question_after_advancing(client):
    interview_id = _start_interview()
    client.post(f"/api/interviews/{interview_id}/answers", json={"answer_text": "my answer"})

    resp = client.get(f"/api/interviews/{interview_id}/transcript")

    body = resp.get_json()["transcript"]
    assert len(body) == 2
    assert body[0]["question"] == "Q1"
    assert body[0]["answer"] == "my answer"
    assert body[0]["answered"] is True
    assert body[1]["question"] == "Q2"
    assert body[1]["answer"] is None
    assert body[1]["answered"] is False


def test_transcript_missing_interview_returns_404(client):
    resp = client.get("/api/interviews/missing/transcript")
    assert resp.status_code == 404
