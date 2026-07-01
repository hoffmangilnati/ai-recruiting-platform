"""Candidate application endpoints (SPEC 2.2, 12, 20).

POST creates an application from a multipart form (resume file + fields +
consent). The state/completed endpoints feed the stateless candidate frontend,
which pulls them to navigate the session (SPEC 16). No login (SPEC decision 7).
"""
from flask import Blueprint, jsonify, request

from app.services.application_service import ApplicationError, application_service

applications_bp = Blueprint("applications", __name__)


@applications_bp.post("/api/resumes/prefill")
def prefill_resume():
    # Dashboard "quick path": parse an uploaded CV and return fields to pre-fill
    # the form. No DB write; required fields are still enforced at submission.
    file = request.files.get("resume")
    if file is None:
        return jsonify({"errors": ["resume file is required"]}), 400
    try:
        result = application_service.prefill_from_resume(file.filename, file.read())
    except ApplicationError as exc:
        return jsonify({"errors": exc.errors}), 400
    return jsonify(result), 200


@applications_bp.post("/api/applications")
def create_application():
    file = request.files.get("resume")
    if file is None:
        return jsonify({"errors": ["resume file is required"]}), 400
    try:
        application = application_service.create_application(
            request.form.to_dict(), file.filename, file.read()
        )
    except ApplicationError as exc:
        return jsonify({"errors": exc.errors}), 400
    return jsonify(
        {"application_id": application.id, "status": application.status}
    ), 201


@applications_bp.get("/api/applications/<application_id>/state")
def get_state(application_id):
    state = application_service.get_state(application_id)
    if state is None:
        return jsonify({"errors": ["application not found"]}), 404
    return jsonify(state), 200


@applications_bp.get("/api/applications/<application_id>/completed")
def get_completed(application_id):
    completed = application_service.get_completed(application_id)
    if completed is None:
        return jsonify({"errors": ["application not found"]}), 404
    return jsonify(completed), 200
