"""Admin candidate-message endpoints (SPEC 4, 12, decision 4).

Open this phase. TODO(auth): require admin authentication before P7 hardening.

* POST /api/admin/applications/<id>/message        — generate (or regenerate) the
  accept/reject draft from the resolved final decision.
* GET  /api/admin/applications/<id>/message        — the current draft/sent message.
* POST /api/admin/applications/<id>/message/send    — approve & send (optional
  edited "body" in the payload); marks the message sent.
"""
from flask import Blueprint, jsonify, request

from app.services.message_service import MessageError, message_service

admin_messages_bp = Blueprint("admin_messages", __name__)


def _message_dict(message) -> dict:
    return {
        "application_id": message.application_id,
        "type": message.type,
        "body": message.body,
        "status": message.status,
        "sent_by": message.sent_by,
        "sent_at": message.sent_at,
        "created_at": message.created_at,
    }


@admin_messages_bp.post("/api/admin/applications/<application_id>/message")
def generate_message(application_id):
    try:
        draft = message_service.generate_draft(application_id)
    except MessageError as exc:
        return jsonify({"errors": [exc.message]}), 400
    return jsonify(_message_dict(draft)), 201


@admin_messages_bp.get("/api/admin/applications/<application_id>/message")
def get_message(application_id):
    message = message_service.get_message(application_id)
    if message is None:
        return jsonify({"errors": ["no message for this application"]}), 404
    return jsonify(_message_dict(message)), 200


@admin_messages_bp.post("/api/admin/applications/<application_id>/message/send")
def send_message(application_id):
    body = request.get_json(silent=True) or {}
    try:
        sent = message_service.send(
            application_id, body=body.get("body"), sent_by=body.get("sent_by")
        )
    except MessageError as exc:
        return jsonify({"errors": [exc.message]}), 400
    return jsonify(_message_dict(sent)), 200
