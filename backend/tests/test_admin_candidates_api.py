"""Tests for the admin candidate review API (SPEC 4.5, 4.6, 12).

Covers the Candidate List, Candidate Detail and Screening Report read views.
The routes are registered by ``create_app`` (the wire step). Singletons are not
reset between tests, so assertions check membership of a uniquely-created
application rather than absolute counts.
"""
import pytest

from app import create_app
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.screening_service import screening_service


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def _payload(must_have: list[str]) -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": must_have, "nice_to_have": []},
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


def _make_application(must_have=("Python",), resume_text="Python everywhere."):
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload(list(must_have)))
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
    return candidate.id, application.id


def test_list_candidates_includes_created_application(client):
    candidate_id, application_id = _make_application()

    resp = client.get("/api/admin/candidates")

    assert resp.status_code == 200
    rows = {r["application_id"]: r for r in resp.get_json()}
    assert application_id in rows
    row = rows[application_id]
    assert row["candidate_name"] == "Dana Cohen"
    assert row["job_title"] == "Backend Engineer"
    assert row["status"] == "Applied"


def test_get_candidate_detail_returns_candidate_and_application(client):
    candidate_id, application_id = _make_application()

    resp = client.get(f"/api/admin/candidates/{candidate_id}")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["candidate"]["id"] == candidate_id
    assert body["candidate"]["full_name"] == "Dana Cohen"
    assert body["application"]["id"] == application_id
    assert body["application"]["job_title"] == "Backend Engineer"


def test_get_candidate_missing_returns_404(client):
    resp = client.get("/api/admin/candidates/does-not-exist")
    assert resp.status_code == 404
    assert resp.get_json()["errors"]


def test_reports_404_before_screening(client):
    _, application_id = _make_application()
    resp = client.get(f"/api/admin/applications/{application_id}/reports")
    assert resp.status_code == 404


def test_reports_200_after_screening_exposes_both_agents(client):
    _, application_id = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Senior engineer skilled in Python and Flask.",
    )
    screening_service.run_screening(application_id)

    resp = client.get(f"/api/admin/applications/{application_id}/reports")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["application_id"] == application_id
    assert body["hr"]["agent"] == "hr"
    assert body["senior"]["agent"] == "senior"
    assert body["total_score"] == (body["hr"]["score"] + body["senior"]["score"]) / 2
    assert body["recommendation"] in ("continue", "reject")
    # Flat aggregated fields the Candidate Detail screen reads (SPEC 11).
    assert body["hr_score"] == body["hr"]["score"]
    assert body["senior_score"] == body["senior"]["score"]
    assert "Python" in body["strengths"] and "Flask" in body["strengths"]


def test_list_candidates_shows_score_after_screening(client):
    _, application_id = _make_application(
        must_have=["Python", "Flask"],
        resume_text="Senior engineer skilled in Python and Flask.",
    )
    screening_service.run_screening(application_id)

    resp = client.get("/api/admin/candidates")

    row = {r["application_id"]: r for r in resp.get_json()}[application_id]
    assert row["current_score"] is not None
    assert row["last_decision"] in ("continue", "reject")
