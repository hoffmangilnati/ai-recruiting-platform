"""Admin job management endpoints (SPEC 12).

Open this phase. TODO(auth): require admin authentication before P7 hardening.
Uses the shared in-memory ``blueprint_service`` singleton so jobs and blueprint
versions stay consistent across admin routes.
"""
from flask import Blueprint, jsonify, request

from app.services.blueprint_service import blueprint_service

admin_jobs_bp = Blueprint("admin_jobs", __name__)


def _job_dict(job) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "status": job.status,
        "current_version_no": job.current_version_no,
        "created_at": job.created_at,
    }


@admin_jobs_bp.post("/api/admin/jobs")
def create_job():
    body = request.get_json(silent=True) or {}
    title = body.get("title")
    if not isinstance(title, str) or not title.strip():
        return jsonify({"errors": ["title is required"]}), 400
    job = blueprint_service.create_job(title.strip())
    return jsonify(_job_dict(job)), 201


@admin_jobs_bp.get("/api/admin/jobs")
def list_jobs():
    status = request.args.get("status")
    jobs = blueprint_service.list_jobs(status)
    return jsonify([_job_dict(j) for j in jobs]), 200


@admin_jobs_bp.get("/api/admin/jobs/<job_id>")
def get_job(job_id):
    job = blueprint_service.get_job(job_id)
    if job is None:
        return jsonify({"errors": ["job not found"]}), 404
    return jsonify(_job_dict(job)), 200


@admin_jobs_bp.patch("/api/admin/jobs/<job_id>")
def update_job(job_id):
    job = blueprint_service.get_job(job_id)
    if job is None:
        return jsonify({"errors": ["job not found"]}), 404
    body = request.get_json(silent=True) or {}
    # Only closing is supported this phase (the sole mutable field via the
    # repository). Title editing arrives with the persistent store.
    if body.get("status") != "closed":
        return jsonify({"errors": ["only {'status': 'closed'} is supported"]}), 400
    closed = blueprint_service.close_job(job_id)
    return jsonify(_job_dict(closed)), 200


@admin_jobs_bp.post("/api/admin/jobs/<job_id>/close")
def close_job(job_id):
    job = blueprint_service.get_job(job_id)
    if job is None:
        return jsonify({"errors": ["job not found"]}), 404
    closed = blueprint_service.close_job(job_id)
    return jsonify(_job_dict(closed)), 200
