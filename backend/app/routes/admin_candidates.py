"""Admin candidate review endpoints (SPEC 4.5, 4.6, 12).

Open this phase. TODO(auth): require admin authentication before P7 hardening.
Reads the shared in-memory ``application_service``/``blueprint_service`` and the
``screening_service`` singletons so the admin sees the same source of truth as
candidate intake and the screening pipeline.

* GET /api/admin/candidates — the Candidate List (name, job, stage, score,
  applied date, last decision).
* GET /api/admin/candidates/<candidate_id> — candidate + application detail.
* GET /api/admin/applications/<application_id>/reports — the screening report
  (404 when none exists yet).

Anti-bias (SPEC section 0): these views surface professional-fit data only.
"""
from flask import Blueprint, jsonify

from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.screening_service import screening_service

admin_candidates_bp = Blueprint("admin_candidates", __name__)


def _job_title(job_id: str) -> str | None:
    job = blueprint_service.get_job(job_id)
    return job.title if job is not None else None


def _candidate_name(candidate_id: str) -> str | None:
    candidate = application_service._candidates.get(candidate_id)
    return candidate.full_name if candidate is not None else None


def _all_applications() -> list:
    # The application repository is keyed by id; read its values directly (no
    # global list accessor this phase, mirroring shared_context's reads).
    return list(application_service._applications._applications.values())


def _current_score(application_id: str) -> float | None:
    report = screening_service.get_report(application_id)
    return report.total_score if report is not None else None


def _last_decision(application_id: str) -> str | None:
    report = screening_service.get_report(application_id)
    return report.recommendation if report is not None else None


def _row(application) -> dict:
    return {
        "application_id": application.id,
        "candidate_id": application.candidate_id,
        "candidate_name": _candidate_name(application.candidate_id),
        "job_id": application.job_id,
        "job_title": _job_title(application.job_id),
        "status": application.status,
        "current_score": _current_score(application.id),
        "applied_at": application.created_at,
        "last_decision": _last_decision(application.id),
    }


def _candidate_dict(candidate) -> dict:
    return {
        "id": candidate.id,
        "full_name": candidate.full_name,
        "email": candidate.email,
        "phone": candidate.phone,
        "created_at": candidate.created_at,
    }


def _application_dict(application) -> dict:
    return {
        "id": application.id,
        "candidate_id": application.candidate_id,
        "job_id": application.job_id,
        "job_title": _job_title(application.job_id),
        "blueprint_version_no": application.blueprint_version_no,
        "status": application.status,
        "availability": application.availability,
        "salary_expectation": application.salary_expectation,
        "note": application.note,
        "consent_at": application.consent_at,
        "created_at": application.created_at,
        "current_score": _current_score(application.id),
        "last_decision": _last_decision(application.id),
    }


def _agent_dict(agent) -> dict:
    return {
        "agent": agent.agent,
        "score": agent.score,
        "strengths": agent.strengths,
        "weaknesses": agent.weaknesses,
        "gaps": agent.gaps,
        "missing_must": agent.missing_must,
        "risks": agent.risks,
        "reason_codes": agent.reason_codes,
        "recommendation": agent.recommendation,
        "explanation": agent.explanation,
        "confidence": agent.confidence,
        "quotes": agent.quotes,
    }


def _merge_unique(*lists) -> list:
    # Union the two agents' lists into the flat report fields (SPEC 11),
    # preserving order and dropping duplicates.
    seen: set[str] = set()
    out: list = []
    for items in lists:
        for item in items:
            key = item if isinstance(item, str) else str(item)
            if key not in seen:
                seen.add(key)
                out.append(item)
    return out


def _report_dict(report) -> dict:
    hr, senior = report.hr, report.senior
    return {
        "application_id": report.application_id,
        # Per-agent detail (SPEC 7.2).
        "hr": _agent_dict(hr),
        "senior": _agent_dict(senior),
        # Flat aggregated fields matching the screening_reports columns (SPEC 11),
        # consumed by the Candidate Detail screen.
        "hr_score": hr.score,
        "senior_score": senior.score,
        "total_score": report.total_score,
        "recommendation": report.recommendation,
        "confidence": report.confidence,
        "partial": report.partial,
        "strengths": _merge_unique(hr.strengths, senior.strengths),
        "weaknesses": _merge_unique(hr.weaknesses, senior.weaknesses),
        "gaps": _merge_unique(hr.gaps, senior.gaps),
        "missing_must": _merge_unique(hr.missing_must, senior.missing_must),
        "risks": _merge_unique(hr.risks, senior.risks),
        "reason_codes": _merge_unique(hr.reason_codes, senior.reason_codes),
        "quotes": _merge_unique(hr.quotes, senior.quotes),
        "explanation": " ".join(
            e for e in (hr.explanation, senior.explanation) if e
        ),
        "created_at": report.created_at,
    }


@admin_candidates_bp.get("/api/admin/candidates")
def list_candidates():
    rows = [_row(a) for a in _all_applications()]
    return jsonify(rows), 200


@admin_candidates_bp.get("/api/admin/candidates/<candidate_id>")
def get_candidate(candidate_id):
    candidate = application_service._candidates.get(candidate_id)
    if candidate is None:
        return jsonify({"errors": ["candidate not found"]}), 404
    application = next(
        (a for a in _all_applications() if a.candidate_id == candidate_id), None
    )
    return jsonify(
        {
            "candidate": _candidate_dict(candidate),
            "application": _application_dict(application)
            if application is not None
            else None,
        }
    ), 200


@admin_candidates_bp.get("/api/admin/applications/<application_id>/reports")
def get_reports(application_id):
    report = screening_service.get_report(application_id)
    if report is None:
        return jsonify({"errors": ["screening report not found"]}), 404
    return jsonify(_report_dict(report)), 200
