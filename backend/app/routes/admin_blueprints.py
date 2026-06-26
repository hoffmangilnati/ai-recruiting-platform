"""Admin blueprint version endpoints (SPEC 8, 12).

Open this phase. TODO(auth): require admin authentication before P7 hardening.
Shares the in-memory ``blueprint_service`` singleton with admin_jobs so jobs
and blueprint versions stay consistent. A POST creates a new frozen version.
"""
from flask import Blueprint, jsonify, request

from app.services.blueprint_service import ValidationError, blueprint_service

admin_blueprints_bp = Blueprint("admin_blueprints", __name__)


def _version_dict(version) -> dict:
    return {
        "job_id": version.job_id,
        "version_no": version.version_no,
        "payload": version.payload,
        "is_active": version.is_active,
        "created_at": version.created_at,
    }


@admin_blueprints_bp.post("/api/admin/jobs/<job_id>/blueprints")
def create_blueprint(job_id):
    if blueprint_service.get_job(job_id) is None:
        return jsonify({"errors": ["job not found"]}), 404
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"errors": ["request body must be a JSON object"]}), 400
    try:
        version = blueprint_service.create_blueprint_version(job_id, payload)
    except ValidationError as exc:
        return jsonify({"errors": exc.errors}), 400
    return jsonify(_version_dict(version)), 201


@admin_blueprints_bp.get("/api/admin/jobs/<job_id>/blueprints")
def get_active_blueprint(job_id):
    if blueprint_service.get_job(job_id) is None:
        return jsonify({"errors": ["job not found"]}), 404
    version = blueprint_service.get_active_blueprint(job_id)
    if version is None:
        return jsonify({"errors": ["no active blueprint"]}), 404
    return jsonify(_version_dict(version)), 200


@admin_blueprints_bp.get("/api/admin/jobs/<job_id>/blueprints/versions")
def list_versions(job_id):
    if blueprint_service.get_job(job_id) is None:
        return jsonify({"errors": ["job not found"]}), 404
    versions = blueprint_service.list_versions(job_id)
    return jsonify([_version_dict(v) for v in versions]), 200


@admin_blueprints_bp.get("/api/admin/jobs/<job_id>/blueprints/versions/<int:version_no>")
def get_version(job_id, version_no):
    if blueprint_service.get_job(job_id) is None:
        return jsonify({"errors": ["job not found"]}), 404
    version = blueprint_service.get_version(job_id, version_no)
    if version is None:
        return jsonify({"errors": ["version not found"]}), 404
    return jsonify(_version_dict(version)), 200
