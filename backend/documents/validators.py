"""Upload checks. The file's content decides its type; the extension alone is never trusted."""

from pathlib import Path

from django.conf import settings
from rest_framework.exceptions import ValidationError

ALLOWED_EXTENSIONS = {".pdf": "pdf", ".txt": "txt"}


def _read_all(upload):
    upload.seek(0)
    data = upload.read()
    upload.seek(0)
    return data


def validate_upload(upload):
    """Return the detected file type ("pdf" or "txt") or raise ValidationError."""
    if upload.size == 0:
        raise ValidationError("The file is empty.")
    if upload.size > settings.MAX_UPLOAD_BYTES:
        raise ValidationError(f"The file is larger than {settings.MAX_UPLOAD_MB} MB.")

    extension = Path(upload.name or "").suffix.lower()
    file_type = ALLOWED_EXTENSIONS.get(extension)
    if file_type is None:
        raise ValidationError("Only PDF and TXT files are supported.")

    if file_type == "pdf":
        upload.seek(0)
        head = upload.read(1024)
        upload.seek(0)
        if b"%PDF-" not in head:
            raise ValidationError("The file is not a valid PDF.")
    else:
        data = _read_all(upload)
        if b"\x00" in data:
            raise ValidationError("The file is not a plain text file.")
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValidationError("Text files must be UTF-8 encoded.") from None

    return file_type


def clean_title(name):
    """Human-readable title from the original filename (no directories, bounded length)."""
    title = Path(name or "").name.strip() or "Untitled"
    return title[:255]
