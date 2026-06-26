"""Shared Context assembly for Crew #1 screening (SPEC 6, 7.1, 7.2).

``build_shared_context`` gathers everything a screening agent needs into a
plain dict: extracted resume text, candidate details, the job, and the active
Job Blueprint (must-have/nice-to-have requirements, criteria, rubrics). It is
pure assembly over the existing singletons/repos and calls no LLM. Inputs are
never mutated; the returned dict is freshly built each call.

Anti-bias (SPEC section 0): this context carries only professional-fit data;
the agents that consume it are instructed never to use protected attributes.
"""
from app.domain.candidate import Application
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service


def build_shared_context(application: Application) -> dict:
    candidate = application_service._candidates.get(application.candidate_id)
    resumes = application_service._resumes.list_by_application(application.id)
    resume_text = resumes[0].extracted_text if resumes else ""

    job = blueprint_service.get_job(application.job_id)
    version = blueprint_service.get_active_blueprint(application.job_id)
    payload = version.payload if version is not None else {}

    requirements = payload.get("requirements", {})
    if not isinstance(requirements, dict):
        requirements = {}
    evaluation = payload.get("evaluation", {})
    if not isinstance(evaluation, dict):
        evaluation = {}
    identity = payload.get("identity", {})
    if not isinstance(identity, dict):
        identity = {}

    return {
        "application_id": application.id,
        "resume_text": resume_text,
        "candidate": {
            "name": candidate.full_name if candidate is not None else "",
            "email": candidate.email if candidate is not None else "",
            "phone": candidate.phone if candidate is not None else "",
        },
        "job": {
            "title": job.title if job is not None else identity.get("title", ""),
            "description": identity.get("description", ""),
        },
        "blueprint": {
            "version_no": version.version_no if version is not None else None,
            "payload": payload,
        },
        "must_have": list(requirements.get("must_have", [])),
        "nice_to_have": list(requirements.get("nice_to_have", [])),
        "criteria": list(evaluation.get("criteria", [])),
        "rubrics": list(payload.get("rubrics", [])),
    }
