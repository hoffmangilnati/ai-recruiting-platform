"""Tests for the admin message + audit API (SPEC 12, 17, decision 4)."""
import pytest

from app import create_app
from app.domain.decision import FinalDecision
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.final_decision_service import final_decision_service


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def _payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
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


def _app_with_decision(outcome: str) -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana Cohen", email="d@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id, job_id=job.id, blueprint_version_no=active.version_no,
        status="Final Decision Pending", availability=None, salary_expectation=None,
        note=None, consent_at="2026-06-26T00:00:00+00:00",
    )
    final_decision_service._finals.save(
        FinalDecision(
            application_id=application.id, outcome=outcome, decided_by="auto",
            final_score=4.5, confidence=1.0, partial_info=False, reason_codes=[],
            summary={}, created_at="2026-06-26T00:00:00+00:00",
        )
    )
    return application.id


def test_message_lifecycle_generate_get_send(client):
    app_id = _app_with_decision("accepted")

    gen = client.post(f"/api/admin/applications/{app_id}/message")
    assert gen.status_code == 201
    assert gen.get_json()["status"] == "draft"
    assert gen.get_json()["type"] == "accept"

    got = client.get(f"/api/admin/applications/{app_id}/message")
    assert got.status_code == 200
    assert got.get_json()["status"] == "draft"

    sent = client.post(
        f"/api/admin/applications/{app_id}/message/send", json={"sent_by": "admin-1"}
    )
    assert sent.status_code == 200
    assert sent.get_json()["status"] == "sent"


def test_generate_message_before_resolution_returns_400(client):
    app_id = _app_with_decision("borderline")
    resp = client.post(f"/api/admin/applications/{app_id}/message")
    assert resp.status_code == 400


def test_get_message_when_none_returns_404(client):
    app_id = _app_with_decision("accepted")
    resp = client.get(f"/api/admin/applications/{app_id}/message")
    assert resp.status_code == 404


def test_send_without_draft_returns_400(client):
    app_id = _app_with_decision("accepted")
    resp = client.post(f"/api/admin/applications/{app_id}/message/send", json={})
    assert resp.status_code == 400


def test_audit_lists_message_sent(client):
    app_id = _app_with_decision("accepted")
    client.post(f"/api/admin/applications/{app_id}/message")
    client.post(f"/api/admin/applications/{app_id}/message/send", json={})

    resp = client.get(f"/api/admin/audit?application_id={app_id}")

    assert resp.status_code == 200
    actions = [log["action"] for log in resp.get_json()]
    assert "message_sent" in actions
