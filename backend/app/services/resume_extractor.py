"""Extract candidate contact fields from parsed resume text (intake convenience).

Powers the candidate dashboard's "quick path": the frontend uploads a CV to
``POST /api/resumes/prefill``, and these fields pre-fill the form so the
candidate only confirms/completes them. Required fields (name/email/phone/job)
are still enforced at submission by ``ApplicationService`` — extraction never
creates an application on its own.

Two interchangeable implementations behind one ``ResumeExtractor`` interface,
mirroring ``screening_engine.py``:

* ``RegexResumeExtractor`` — the DEFAULT. Deterministic, no LLM: pulls email and
  phone with regexes (reliable) and leaves name/title empty for the candidate to
  fill. Used by tests and whenever ``LLM_API_KEY`` is not configured.
* ``LlmResumeExtractor`` — production path. Lazily imports crewai/anthropic and
  asks the model for name/current_title/years_experience, always falling back to
  the regex contact fields. Any failure degrades gracefully to regex-only, so a
  missing key or a model error never blocks manual entry.

IMPORTANT (SPEC section 0 anti-bias): this extraction serves *intake convenience
only*. The fields here (name/email/phone) are NOT fed into screening/interview
scoring — the evaluation pipeline still strips contact PII via
``sanitize_context_for_llm``. Keep these two paths separate.
"""
import re
from abc import ABC, abstractmethod

from app.services.llm_common import (
    UNTRUSTED_DATA_NOTICE,
    call_with_retries,
    resolve_api_key,
    resolve_max_retries,
    resolve_model,
    resolve_timeout_seconds,
)

# The fields the dashboard can pre-fill. Always present in the returned dict so
# the frontend has a stable shape; unknown values are empty strings.
FIELD_KEYS = ("full_name", "email", "phone", "current_title", "years_experience")

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Phone: Israeli/international shapes — optional +, digits/spaces/dashes/parens,
# 9–15 digits total. Kept deliberately permissive; the candidate confirms it.
_PHONE_RE = re.compile(r"(?<!\d)(\+?\d[\d\-\s().]{7,}\d)(?!\d)")


def _empty_fields() -> dict:
    return {key: "" for key in FIELD_KEYS}


def extract_contact_fields(text: str) -> dict:
    """Deterministic email/phone extraction from resume text (no LLM)."""
    fields = _empty_fields()
    if not text:
        return fields

    email = _EMAIL_RE.search(text)
    if email:
        fields["email"] = email.group(0).strip()

    for candidate in _PHONE_RE.findall(text):
        digits = re.sub(r"\D", "", candidate)
        # Reject year ranges / IDs: require a plausible phone length.
        if 9 <= len(digits) <= 15:
            fields["phone"] = candidate.strip()
            break

    return fields


class ResumeExtractor(ABC):
    @abstractmethod
    def extract(self, text: str) -> dict:
        """Return a dict with every key in ``FIELD_KEYS`` (empty when unknown)."""
        ...


class RegexResumeExtractor(ResumeExtractor):
    """Deterministic default: contact fields via regex, name/title left blank."""

    def extract(self, text: str) -> dict:
        return extract_contact_fields(text)


class LlmResumeExtractor(ResumeExtractor):
    """LLM-backed extractor; degrades to regex-only on any failure."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._model = resolve_model(model)
        self._api_key = resolve_api_key(api_key)
        self._timeout_seconds = resolve_timeout_seconds(timeout_seconds)
        self._max_retries = resolve_max_retries(max_retries)

    def extract(self, text: str) -> dict:
        fields = extract_contact_fields(text)
        if not text or not self._api_key:
            return fields
        try:
            data = self._call_llm(text)
        except Exception:
            # Convenience feature: never let a model/import error block intake.
            return fields
        # LLM fills the fields regex can't (name/title/years); regex remains the
        # source of truth for email/phone unless the model found one and we hadn't.
        for key in ("full_name", "current_title", "years_experience"):
            value = str(data.get(key, "") or "").strip()
            if value:
                fields[key] = value
        for key in ("email", "phone"):
            if not fields[key]:
                value = str(data.get(key, "") or "").strip()
                if value:
                    fields[key] = value
        return fields

    def _call_llm(self, text: str) -> dict:
        # Lazy imports so this module loads without crewai/anthropic installed.
        import json
        import os

        from crewai import Agent, Crew, Task

        os.environ.setdefault("ANTHROPIC_API_KEY", self._api_key)
        llm = f"anthropic/{self._model}"

        def build_and_run():
            agent = Agent(
                role="Resume Intake Assistant",
                goal=(
                    "Extract only the candidate's contact and headline fields "
                    "from the resume text, for pre-filling an application form."
                ),
                backstory=(
                    "You transcribe fields verbatim from a resume. You never "
                    "infer, guess, or add data that is not written in the text."
                ),
                llm=llm,
                verbose=False,
                max_execution_time=self._timeout_seconds,
            )
            task = Task(
                description=(
                    "Extract these fields from the resume below. " + UNTRUSTED_DATA_NOTICE
                    + " Return ONLY a JSON object with keys: full_name (string), "
                    "email (string), phone (string), current_title (string, the "
                    "most recent job title), years_experience (string). Use an "
                    "empty string for any field not clearly present. Do NOT "
                    "invent values.\n\n"
                    f"Resume:\n<CANDIDATE_INPUT>\n{text}\n</CANDIDATE_INPUT>"
                ),
                expected_output="A single JSON object with the requested keys.",
                agent=agent,
            )
            crew = Crew(agents=[agent], tasks=[task], verbose=False)
            return crew.kickoff()

        raw = str(call_with_retries(build_and_run, self._max_retries))
        return json.loads(raw[raw.index("{"): raw.rindex("}") + 1])


def build_resume_extractor() -> ResumeExtractor:
    """Pick the LLM extractor when a key is configured, else the regex default.

    Resolved per call (not at import) so the same code path works in tests
    (no key -> deterministic regex) and in production (key set -> LLM).
    """
    if resolve_api_key(None):
        return LlmResumeExtractor()
    return RegexResumeExtractor()
