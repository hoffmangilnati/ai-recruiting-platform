"""Admin audit-log endpoint (SPEC 12, 17).

Open this phase. TODO(auth): require admin authentication before P7 hardening.

GET /api/admin/audit[?application_id=...] — the append-only trail of pipeline
actions (screening, interview evaluation, final/human decision, message sent).
"""
from flask import Blueprint, jsonify, request

from app.services.audit_service import audit_service

admin_audit_bp = Blueprint("admin_audit", __name__)


def _log_dict(log) -> dict:
    return {
        "id": log.id,
        "application_id": log.application_id,
        "stage": log.stage,
        "action": log.action,
        "agent": log.agent,
        "crew": log.crew,
        "model": log.model,
        "detail": log.detail,
        "ts": log.ts,
    }


@admin_audit_bp.get("/api/admin/audit")
def list_audit():
    application_id = request.args.get("application_id")
    logs = audit_service.list_logs(application_id)
    return jsonify([_log_dict(log) for log in logs]), 200
