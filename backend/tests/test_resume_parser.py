import io
import zipfile

import pytest
from docx import Document
from fpdf import FPDF

from app.services.resume_parser import (
    MAX_DOCX_UNCOMPRESSED_BYTES,
    MAX_PDF_PAGES,
    ResumeParseError,
    UnsupportedFileType,
    parse_resume,
)

MARKER = "CANDIDATE_MARKER_42"


def _make_docx() -> bytes:
    document = Document()
    document.add_paragraph(MARKER)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _make_pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, MARKER)
    return bytes(pdf.output())


def test_parse_docx_extracts_text():
    file_type, text = parse_resume("resume.docx", _make_docx())
    assert file_type == "docx"
    assert MARKER in text


def test_parse_pdf_extracts_text():
    file_type, text = parse_resume("resume.pdf", _make_pdf())
    assert file_type == "pdf"
    assert MARKER in text


def test_unsupported_file_type_raises():
    with pytest.raises(UnsupportedFileType):
        parse_resume("resume.txt", b"plain text")


def test_empty_pdf_raises_parse_error():
    with pytest.raises(ResumeParseError):
        parse_resume("resume.pdf", b"")


def test_corrupt_pdf_raises_parse_error():
    with pytest.raises(ResumeParseError):
        parse_resume("resume.pdf", b"%PDF-1.4 truncated and broken")


def test_corrupt_docx_raises_parse_error():
    with pytest.raises(ResumeParseError):
        parse_resume("resume.docx", b"this is not a zip archive")


def test_pdf_exceeding_page_limit_raises():
    pdf = FPDF()
    for _ in range(MAX_PDF_PAGES + 1):
        pdf.add_page()
    with pytest.raises(ResumeParseError):
        parse_resume("resume.pdf", bytes(pdf.output()))


def test_docx_decompression_bomb_rejected():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * (MAX_DOCX_UNCOMPRESSED_BYTES + 1))
    with pytest.raises(ResumeParseError):
        parse_resume("resume.docx", buffer.getvalue())
