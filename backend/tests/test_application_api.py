import io

import pytest
from docx import Document

from app import create_app
from app.repositories.storage import LocalStorage
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Inject a temp storage dir so uploaded resumes do not persist on disk.
    monkeypatch.setattr(application_service, "_storage", LocalStorage(str(tmp_path)))
    # create_app registers the candidate route blueprints (Wire step).
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def _valid_payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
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


def _docx_bytes(text: str = "CANDIDATE RESUME") -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _open_job(title: str = "Backend Engineer") -> str:
    job = blueprint_service.create_job(title)
    blueprint_service.create_blueprint_version(job.id, _valid_payload())
    return job.id


def _form(job_id: str, **overrides) -> dict:
    data = {
        "job_id": job_id,
        "full_name": "Dana Cohen",
        "email": "dana@example.com",
        "phone": "0500000000",
        "consent": "true",
        "resume": (io.BytesIO(_docx_bytes()), "resume.docx"),
    }
    data.update(overrides)
    return data


def _create_application(client, job_id: str) -> str:
    resp = client.post(
        "/api/applications", data=_form(job_id), content_type="multipart/form-data"
    )
    assert resp.status_code == 201
    return resp.get_json()["application_id"]


def test_valid_application_returns_201_applied(client):
    job_id = _open_job()
    resp = client.post(
        "/api/applications", data=_form(job_id), content_type="multipart/form-data"
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["status"] == "Applied"
    assert body["application_id"]


def test_application_source_defaults_form_and_accepts_cv(client):
    job_id = _open_job()

    # No source field -> candidates.source defaults to 'form'.
    app_id = _create_application(client, job_id)
    app_obj = application_service._applications.get(app_id)
    assert application_service._candidates.get(app_obj.candidate_id).source == "form"

    # Explicit source=cv (dashboard quick path) is persisted.
    resp = client.post(
        "/api/applications",
        data=_form(job_id, source="cv"),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    cv_app = application_service._applications.get(resp.get_json()["application_id"])
    assert application_service._candidates.get(cv_app.candidate_id).source == "cv"


def test_application_without_consent_returns_400(client):
    job_id = _open_job()
    data = _form(job_id)
    del data["consent"]
    resp = client.post(
        "/api/applications", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    errors = resp.get_json()["errors"]
    assert any("consent" in e for e in errors)


def test_unsupported_file_type_returns_400(client):
    job_id = _open_job()
    data = _form(job_id, resume=(io.BytesIO(b"plain text"), "resume.txt"))
    resp = client.post(
        "/api/applications", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert resp.get_json()["errors"]


def test_unparseable_resume_returns_400_and_persists_nothing(client):
    job_id = _open_job()
    data = _form(job_id, resume=(io.BytesIO(b"not a real docx file"), "resume.docx"))
    resp = client.post(
        "/api/applications", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert resp.get_json()["errors"]
    # No orphaned application/candidate/file persisted on parse failure.
    assert application_service._applications.list_by_job(job_id) == []


def test_application_to_nonexistent_job_returns_400(client):
    data = _form("does-not-exist")
    resp = client.post(
        "/api/applications", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert any("job" in e for e in resp.get_json()["errors"])


def test_application_to_closed_job_returns_400(client):
    job_id = _open_job()
    blueprint_service.close_job(job_id)
    resp = client.post(
        "/api/applications", data=_form(job_id), content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert any("open" in e for e in resp.get_json()["errors"])


def test_get_state_returns_status_and_step(client):
    job_id = _open_job()
    application_id = _create_application(client, job_id)
    resp = client.get(f"/api/applications/{application_id}/state")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "Applied"
    assert body["job_title"] == "Backend Engineer"
    assert body["current_step"] == "submitted"


def test_get_state_missing_application_returns_404(client):
    resp = client.get("/api/applications/missing/state")
    assert resp.status_code == 404


def test_get_completed_returns_message(client):
    job_id = _open_job()
    application_id = _create_application(client, job_id)
    resp = client.get(f"/api/applications/{application_id}/completed")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "Applied"
    assert body["message"]


def test_list_jobs_includes_open_job(client):
    job_id = _open_job("Data Analyst")
    resp = client.get("/api/jobs")
    assert resp.status_code == 200
    jobs = resp.get_json()
    listed = {j["id"]: j for j in jobs}
    assert job_id in listed
    assert listed[job_id]["title"] == "Data Analyst"
    assert listed[job_id]["description"] == "Build APIs"


def test_get_closed_job_returns_404(client):
    job_id = _open_job()
    blueprint_service.close_job(job_id)
    resp = client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 404
