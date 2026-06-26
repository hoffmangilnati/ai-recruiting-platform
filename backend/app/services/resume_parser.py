"""Resume parsing: extract plain text from PDF/DOCX uploads (SPEC 2.2, 5).

Scanned PDFs without a text layer extract to empty text (no OCR this phase,
SPEC risk 6). Unsupported extensions are rejected up front. Corrupt, truncated,
empty, password-protected, or content-spoofed files raise ``ResumeParseError``
so the caller can reject them cleanly (SPEC נספח ג': דחייה אם קובץ לא-תקין).
Resource bounds (page count, DOCX uncompressed size) guard against
decompression/extraction bombs within the 5 MB upload cap (SPEC 18).
"""
import io
import zipfile
from os.path import splitext

from docx import Document
from pypdf import PdfReader

# A 5 MB upload can inflate to multi-GB; bound the work before/while parsing.
MAX_PDF_PAGES = 50
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB


class UnsupportedFileType(Exception):
    def __init__(self, file_type: str) -> None:
        super().__init__(f"unsupported resume file type: {file_type}")
        self.file_type = file_type


class ResumeParseError(Exception):
    """A supported file could not be parsed (corrupt/truncated/empty/
    password-protected) or exceeded a resource bound (decompression bomb)."""


def parse_resume(filename: str, data: bytes) -> tuple[str, str]:
    file_type = splitext(filename)[1].lower().lstrip(".")
    if file_type == "pdf":
        return file_type, _parse_pdf(data)
    if file_type == "docx":
        return file_type, _parse_docx(data)
    raise UnsupportedFileType(file_type)


def _parse_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ResumeParseError(f"pdf exceeds {MAX_PDF_PAGES}-page limit")
        pages = [page.extract_text() or "" for page in reader.pages]
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError("could not parse pdf resume") from exc
    return "\n".join(pages).strip()


def _parse_docx(data: bytes) -> str:
    try:
        _reject_docx_bomb(data)
        document = Document(io.BytesIO(data))
        paragraphs = [p.text for p in document.paragraphs]
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError("could not parse docx resume") from exc
    return "\n".join(paragraphs).strip()


def _reject_docx_bomb(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        total = sum(info.file_size for info in archive.infolist())
    if total > MAX_DOCX_UNCOMPRESSED_BYTES:
        raise ResumeParseError("docx uncompressed size exceeds limit")
