"""Tests for the admin Final Review API (SPEC 4.7, 12, decision 2)."""
import pytest

from app import create_app
from app.domain.evaluation import AgentEvaluation
from app.domain.screening import AgentScreening, ScreeningReport
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.final_decision_service import final_decision_service
from app.services.interview_evaluation_service import interview_evaluation_service
from app.services.interview_service import interview_service
from app.services.screening_service import screening_service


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
            "criteria": [{"name": "fit", "description": "fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {"id": "f0", "stage": "first", "owner_agent": "shared", "text": "Q", "rubric_id": "r1"},
            {"id": "x0", "stage": "executive", "owner_agent": "shared", "text": "X", "rubric_id": "r1"},
        ],
        "rubrics": [{"id": "r1", "name": "r", "min_passing_score": 3, "recommended_score": 4}],
        "thresholds": {"pass_threshold": 3.0, "strong_threshold": 4.0, "hard_gate_blocks_interview": True},
    }


def _seed(score: float) -> str:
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
        status="Executive Interview In Progress",
        availability=None,
        salary_expectation=None,
        note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    app_id = application.id

    def screening(s):
        return AgentScreening(
            agent="hr", score=s, strengths=[], weaknesses=[], gaps=[],
            missing_must=[], risks=[], reason_codes=[], recommendation="continue",
            explanation="", confidence=1.0, quotes=[],
        )

    screening_service._reports.save_report(
        ScreeningReport(
            application_id=app_id, hr=screening(score), senior=screening(score),
            total_score=score, recommendation="continue", confidence=1.0,
            partial=False, created_at="2026-06-26T00:00:00+00:00",
        )
    )

    def ev(name, crew, stage):
        return AgentEvaluation(
            agent_name=name, crew_name=crew, stage=stage, overall_score=score,
            reasoning="", confidence=1.0, partial=False, rubric_scores=[], reason_codes=[],
        )

    first_iv = interview_service.start_interview(app_id, "first")
    interview_evaluation_service._evaluations.save_for_interview(
        first_iv.id, [ev("hr", "first_interview", "first"), ev("senior", "first_interview", "first")]
    )
    exec_iv = interview_service.start_interview(app_id, "executive")
    interview_evaluation_service._evaluations.save_for_interview(
        exec_iv.id,
        [ev("manager", "executive_interview", "executive"), ev("executive", "executive_interview", "executive")],
    )
    return app_id


def test_final_review_bundle_has_all_parts(client):
    app_id = _seed(4.5)
    final_decision_service.finalize(app_id)

    resp = client.get(f"/api/admin/applications/{app_id}/final-review")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["candidate"]["full_name"] == "Dana"
    assert body["screening_report"]["total_score"] == 4.5
    assert {i["stage"] for i in body["interviews"]} == {"first", "executive"}
    assert body["final_decision"]["outcome"] == "accepted"


def test_final_review_missing_application_returns_404(client):
    resp = client.get("/api/admin/applications/missing/final-review")
    assert resp.status_code == 404


def test_decision_resolves_borderline(client):
    app_id = _seed(3.5)  # borderline
    final_decision_service.finalize(app_id)

    resp = client.post(
        f"/api/admin/applications/{app_id}/decision", json={"decision": "accept"}
    )

    assert resp.status_code == 200
    assert resp.get_json()["outcome"] == "accepted"
    assert application_service.get_application(app_id).status == "Accepted"


def test_decision_invalid_value_returns_400(client):
    app_id = _seed(3.5)
    final_decision_service.finalize(app_id)
    resp = client.post(
        f"/api/admin/applications/{app_id}/decision", json={"decision": "maybe"}
    )
    assert resp.status_code == 400


def test_decision_on_non_borderline_returns_400(client):
    app_id = _seed(4.5)  # auto-accepted
    final_decision_service.finalize(app_id)
    resp = client.post(
        f"/api/admin/applications/{app_id}/decision", json={"decision": "accept"}
    )
    assert resp.status_code == 400
