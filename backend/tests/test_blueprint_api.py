import pytest

from app import create_app


@pytest.fixture
def admin_client():
    # The app factory registers the admin blueprints (the Wire step), so the
    # default app already exposes the admin job/blueprint endpoints.
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def _valid_payload() -> dict:
    return {
        "evaluation": {
            "criteria": [
                {"name": "fit", "description": "overall fit", "weight": 100}
            ],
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


def _invalid_payload() -> dict:
    payload = _valid_payload()
    # Break the criteria-weight invariant (must sum to 100).
    payload["evaluation"]["criteria"][0]["weight"] = 50
    return payload


def _create_job(client, title: str = "Backend Engineer") -> str:
    resp = client.post("/api/admin/jobs", json={"title": title})
    assert resp.status_code == 201
    return resp.get_json()["id"]


def test_create_job(admin_client):
    resp = admin_client.post("/api/admin/jobs", json={"title": "Backend Engineer"})
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["title"] == "Backend Engineer"
    assert body["status"] == "open"
    assert body["current_version_no"] is None


def test_post_valid_blueprint_creates_version_1(admin_client):
    job_id = _create_job(admin_client)
    resp = admin_client.post(
        f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload()
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["version_no"] == 1
    assert body["is_active"] is True
    job = admin_client.get(f"/api/admin/jobs/{job_id}").get_json()
    assert job["current_version_no"] == 1


def test_post_invalid_blueprint_returns_400_with_errors(admin_client):
    job_id = _create_job(admin_client)
    resp = admin_client.post(
        f"/api/admin/jobs/{job_id}/blueprints", json=_invalid_payload()
    )
    assert resp.status_code == 400
    body = resp.get_json()
    assert isinstance(body["errors"], list)
    assert body["errors"]


def test_post_malformed_payload_types_returns_400_not_500(admin_client):
    # Wrong container types must yield a deterministic 400, never a 500.
    job_id = _create_job(admin_client)
    for body in ({"evaluation": "x"}, {"questions": 1}, {"thresholds": []}):
        resp = admin_client.post(
            f"/api/admin/jobs/{job_id}/blueprints", json=body
        )
        assert resp.status_code == 400
        assert resp.get_json()["errors"]


def test_second_version_increments_and_deactivates_previous(admin_client):
    job_id = _create_job(admin_client)
    admin_client.post(f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload())
    resp = admin_client.post(
        f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload()
    )
    assert resp.status_code == 201
    assert resp.get_json()["version_no"] == 2

    versions = admin_client.get(
        f"/api/admin/jobs/{job_id}/blueprints/versions"
    ).get_json()
    assert len(versions) == 2
    by_no = {v["version_no"]: v for v in versions}
    assert by_no[1]["is_active"] is False
    assert by_no[2]["is_active"] is True


def test_get_active_returns_latest_version(admin_client):
    job_id = _create_job(admin_client)
    admin_client.post(f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload())
    admin_client.post(f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload())
    resp = admin_client.get(f"/api/admin/jobs/{job_id}/blueprints")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["version_no"] == 2
    assert body["is_active"] is True


def test_get_specific_version(admin_client):
    job_id = _create_job(admin_client)
    admin_client.post(f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload())
    admin_client.post(f"/api/admin/jobs/{job_id}/blueprints", json=_valid_payload())
    resp = admin_client.get(f"/api/admin/jobs/{job_id}/blueprints/versions/1")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["version_no"] == 1
    assert body["is_active"] is False
