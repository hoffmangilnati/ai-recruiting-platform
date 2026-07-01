"""Tests for CV field extraction and the /api/resumes/prefill endpoint.

Covers the candidate dashboard "quick path": upload a resume, get fields back
to pre-fill the form (no DB write). The default extractor is deterministic
(regex, no LLM) since the test suite leaves LLM_API_KEY unset.
"""
import io

import pytest
from docx import Document

from app import create_app
from app.services.resume_extractor import extract_contact_fields


def _docx_bytes(text: str) -> bytes:
    document = Document()
    for line in text.split("\n"):
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


# ---- pure extractor ------------------------------------------------------
def test_extract_contact_fields_finds_email_and_phone():
    text = "Dana Cohen\nSenior Engineer\ndana.cohen@example.com\n052-1234567"
    fields = extract_contact_fields(text)
    assert fields["email"] == "dana.cohen@example.com"
    assert "".join(c for c in fields["phone"] if c.isdigit()) == "0521234567"


def test_extract_contact_fields_empty_text_returns_blank_shape():
    fields = extract_contact_fields("")
    assert fields == {
        "full_name": "",
        "email": "",
        "phone": "",
        "current_title": "",
        "years_experience": "",
    }


def test_extract_ignores_non_phone_digit_runs():
    # A 4-digit year must not be picked up as a phone number.
    fields = extract_contact_fields("Worked 2019 at ACME. No contact given.")
    assert fields["phone"] == ""


# ---- endpoint ------------------------------------------------------------
def test_prefill_returns_extracted_fields(client):
    data = {
        "resume": (
            io.BytesIO(_docx_bytes("Dana Cohen\ndana@example.com\n0501234567")),
            "cv.docx",
        )
    }
    resp = client.post(
        "/api/resumes/prefill", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["parse_ok"] is True
    assert body["fields"]["email"] == "dana@example.com"
    assert body["fields"]["phone"]


def test_prefill_missing_file_returns_400(client):
    resp = client.post(
        "/api/resumes/prefill", data={}, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert resp.get_json()["errors"]


def test_prefill_unsupported_type_returns_400(client):
    data = {"resume": (io.BytesIO(b"plain text"), "cv.txt")}
    resp = client.post(
        "/api/resumes/prefill", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert resp.get_json()["errors"]


def test_prefill_unreadable_docx_returns_400(client):
    data = {"resume": (io.BytesIO(b"not a real docx"), "cv.docx")}
    resp = client.post(
        "/api/resumes/prefill", data=data, content_type="multipart/form-data"
    )
    assert resp.status_code == 400
    assert resp.get_json()["errors"]
