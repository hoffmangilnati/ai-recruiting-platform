"""Public job listing endpoints (SPEC 3.1, 12).

Open to candidates (no login, SPEC decision 7). Only open jobs are exposed,
each with a short description drawn from its active blueprint. Reuses the shared
``blueprint_service`` singleton so candidates read the same source of truth as
the admin.
"""
from flask import Blueprint, jsonify

from app.services.blueprint_service import blueprint_service

public_jobs_bp = Blueprint("public_jobs", __name__)


def _short_description(job_id: str) -> str | None:
    version = blueprint_service.get_active_blueprint(job_id)
    if version is None:
        return None
    identity = version.payload.get("identity", {})
    if isinstance(identity, dict):
        return identity.get("description")
    return None


def _public_job_dict(job) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "description": _short_description(job.id),
    }


@public_jobs_bp.get("/api/jobs")
def list_jobs():
    jobs = blueprint_service.list_jobs("open")
    return jsonify([_public_job_dict(j) for j in jobs]), 200


@public_jobs_bp.get("/api/jobs/<job_id>")
def get_job(job_id):
    job = blueprint_service.get_job(job_id)
    if job is None or job.status != "open":
        return jsonify({"errors": ["job not found"]}), 404
    return jsonify(_public_job_dict(job)), 200
