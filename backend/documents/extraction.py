"""Text extraction from stored documents, page by page."""

import re

from django.conf import settings
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class ExtractionError(Exception):
    """A user-facing reason why the document can't be processed."""


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACES = re.compile(r"[ \t]+")
_BLANK_LINES = re.compile(r"\n{3,}")


def normalize_text(text):
    # PostgreSQL text columns can't hold NUL bytes; other control characters are noise.
    text = _CONTROL_CHARS.sub(" ", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = _SPACES.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    return _BLANK_LINES.sub("\n\n", text).strip()


def extract_pdf(file):
    try:
        reader = PdfReader(file)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("The PDF is password-protected.")
        page_count = len(reader.pages)
    except PdfReadError as exc:
        raise ExtractionError("The PDF file is damaged or can't be read.") from exc

    if page_count > settings.MAX_PDF_PAGES:
        raise ExtractionError(f"The PDF has {page_count} pages; the limit is {settings.MAX_PDF_PAGES}.")

    pages = []
    for page in reader.pages:
        try:
            pages.append(normalize_text(page.extract_text() or ""))
        except Exception:  # noqa: BLE001 (one broken page must not lose the whole document)
            pages.append("")
    return pages


def extract_txt(file):
    raw = file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ExtractionError("Text files must be UTF-8 encoded.") from exc
    return [normalize_text(text)]


def extract_pages(document):
    """Return a list of page texts (index 0 = page 1)."""
    with document.file.open("rb") as file:
        pages = extract_pdf(file) if document.file_type == "pdf" else extract_txt(file)

    if not any(pages):
        raise ExtractionError("No text found. Scanned PDFs (images) are not supported yet.")
    return pages
