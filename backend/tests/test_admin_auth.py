"""Tests for the admin authentication gate (SPEC 18).

When ADMIN_API_TOKEN is set, /api/admin/* requires the token; public candidate
routes never do. When it is unset (the default the rest of the suite relies on),
admin routes stay open.
"""
import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_admin_open_when_no_token_configured(client, monkeypatch):
    monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
    assert client.get("/api/admin/candidates").status_code == 200


def test_admin_requires_token_when_configured(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret")
    assert client.get("/api/admin/candidates").status_code == 401


def test_admin_accepts_correct_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret")
    resp = client.get("/api/admin/candidates", headers={"X-Admin-Token": "s3cret"})
    assert resp.status_code == 200


def test_admin_accepts_bearer_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret")
    resp = client.get(
        "/api/admin/candidates", headers={"Authorization": "Bearer s3cret"}
    )
    assert resp.status_code == 200


def test_admin_rejects_wrong_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret")
    resp = client.get("/api/admin/candidates", headers={"X-Admin-Token": "nope"})
    assert resp.status_code == 401


def test_public_routes_never_gated(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret")
    # A public candidate endpoint must stay open even with the admin token set.
    assert client.get("/api/jobs").status_code == 200
