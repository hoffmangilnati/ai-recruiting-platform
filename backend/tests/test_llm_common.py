"""Tests for the real-engine helpers shared by screening_engine.py and
interview_engine.py (P7 hardening: DRY retry/timeout logic, PII stripping).
"""
import pytest

from app.services.llm_common import (
    call_with_retries,
    resolve_max_retries,
    resolve_timeout_seconds,
    sanitize_context_for_llm,
)


def test_call_with_retries_retries_once_then_succeeds():
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 2:
            raise RuntimeError("transient")
        return "ok"

    assert call_with_retries(flaky, max_retries=1) == "ok"
    assert calls["n"] == 2


def test_call_with_retries_raises_after_exhausting_retries():
    def always_fails():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        call_with_retries(always_fails, max_retries=1)


def test_resolve_timeout_seconds_uses_default_when_env_empty(monkeypatch):
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "")
    assert resolve_timeout_seconds(None) == 60


def test_resolve_timeout_seconds_reads_env(monkeypatch):
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "30")
    assert resolve_timeout_seconds(None) == 30


def test_resolve_timeout_seconds_explicit_zero_is_respected():
    assert resolve_timeout_seconds(0) == 0


def test_resolve_max_retries_uses_default_when_env_empty(monkeypatch):
    monkeypatch.setenv("LLM_MAX_RETRIES", "")
    assert resolve_max_retries(None) == 1


def test_sanitize_context_for_llm_strips_candidate_contact_info():
    context = {
        "candidate": {"name": "Dana Cohen", "email": "d@example.com", "phone": "050"},
        "resume_text": "Python developer",
        "must_have": ["Python"],
    }

    sanitized = sanitize_context_for_llm(context)

    assert "candidate" not in sanitized
    assert sanitized["resume_text"] == "Python developer"
    assert sanitized["must_have"] == ["Python"]
    # Original is untouched.
    assert "candidate" in context
