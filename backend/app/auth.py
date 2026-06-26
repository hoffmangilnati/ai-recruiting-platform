"""Admin authentication gate (SPEC 18).

A pragmatic MVP gate over the open admin API: when ``ADMIN_API_TOKEN`` is set, the
admin endpoints require a matching token (``X-Admin-Token`` header or
``Authorization: Bearer <token>``); when it is unset (dev / tests) the endpoints
stay open. Full Supabase Auth (JWT verification, RBAC) is a later step — this
closes the "anyone can read candidate PII" gap without a heavy dependency.

Compares tokens with ``hmac.compare_digest`` to avoid timing leaks.
"""
import hmac
import os

from flask import jsonify, request


def _provided_token() -> str | None:
    header = request.headers.get("X-Admin-Token")
    if header:
        return header
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[len("Bearer ") :]
    return None


def enforce_admin():
    """Blueprint ``before_request`` guard. Returns a 401 response to short-circuit
    the request when a token is configured but missing/incorrect; returns None to
    allow the request through."""
    expected = os.environ.get("ADMIN_API_TOKEN")
    if not expected:
        return None  # gate disabled (dev / tests)
    provided = _provided_token()
    if provided is None or not hmac.compare_digest(provided, expected):
        return jsonify({"errors": ["admin authentication required"]}), 401
    return None
