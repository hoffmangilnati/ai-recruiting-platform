"""Tests for create_app()'s production-readiness guard and Sentry wiring (P7).

APP_ENV/SECRET_KEY/ALLOWED_ORIGINS/ADMIN_API_TOKEN are read fresh from
os.environ at call time (same pattern as RATELIMIT_ENABLED), so these are
testable via monkeypatch without needing to reload the app.config module.
"""
import pytest

from app import create_app

_VALID_PROD_ENV = {
    "APP_ENV": "production",
    "SECRET_KEY": "a-real-production-secret",
    "ALLOWED_ORIGINS": "https://example.com",
    "ADMIN_API_TOKEN": "a-real-admin-token",
}


def _set_env(monkeypatch, **overrides) -> None:
    env = {**_VALID_PROD_ENV, **overrides}
    for key, value in env.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)


def test_dev_defaults_boot_fine_when_app_env_not_production(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
    create_app()  # must not raise


def test_production_rejects_default_secret_key(monkeypatch):
    _set_env(monkeypatch, SECRET_KEY=None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_production_rejects_example_placeholder_secret_key(monkeypatch):
    _set_env(monkeypatch, SECRET_KEY="change-me")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_production_rejects_wildcard_allowed_origins(monkeypatch):
    _set_env(monkeypatch, ALLOWED_ORIGINS=None)
    with pytest.raises(RuntimeError, match="ALLOWED_ORIGINS"):
        create_app()


def test_production_rejects_missing_admin_token(monkeypatch):
    _set_env(monkeypatch, ADMIN_API_TOKEN=None)
    with pytest.raises(RuntimeError, match="ADMIN_API_TOKEN"):
        create_app()


def test_production_boots_with_all_real_values(monkeypatch):
    _set_env(monkeypatch)
    create_app()  # must not raise


def test_production_guard_is_case_insensitive_and_trims_whitespace(monkeypatch):
    _set_env(monkeypatch, APP_ENV=" Production ", SECRET_KEY=None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_sentry_init_skipped_when_dsn_unset(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    calls = []
    monkeypatch.setattr("sentry_sdk.init", lambda **kwargs: calls.append(kwargs))

    create_app()

    assert calls == []


def test_sentry_init_called_when_dsn_set_with_pii_scrubbing(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://example.invalid/123")
    monkeypatch.setenv("APP_ENV", "staging")
    calls = []
    monkeypatch.setattr("sentry_sdk.init", lambda **kwargs: calls.append(kwargs))

    create_app()

    assert len(calls) == 1
    assert calls[0]["dsn"] == "https://example.invalid/123"
    assert calls[0]["environment"] == "staging"
    # Candidate PII (resume text, names, emails) must never reach Sentry.
    assert calls[0]["send_default_pii"] is False
    assert calls[0]["max_request_body_size"] == "never"
    assert calls[0]["include_local_variables"] is False
