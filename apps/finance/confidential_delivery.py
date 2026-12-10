"""Confidential file and receipt HTTP delivery helpers (P021-B5 / F-FILE-01/02)."""

from __future__ import annotations

import re
from pathlib import Path

from django.http import FileResponse, HttpResponse

_DISPOSITION_UNSAFE = re.compile(r'[\r\n"\\]')
_ASCII_SAFE = re.compile(r"[^A-Za-z0-9._\- ]+")

KIND_EXTENSIONS = {
    "application/pdf": {".pdf"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
}


def apply_confidential_headers(response: HttpResponse) -> HttpResponse:
    """Mark confidential delivery as private and non-cacheable."""
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Pragma"] = "no-cache"
    return response


def safe_content_disposition_filename(name: str, *, fallback: str = "download") -> str:
    """Return a header-safe ASCII filename (untrusted originals)."""
    base = Path(name or fallback).name
    base = base.replace("..", "").strip() or fallback
    cleaned = _DISPOSITION_UNSAFE.sub("_", base)
    cleaned = _ASCII_SAFE.sub("_", cleaned).strip(" ._") or fallback
    return cleaned[:180]


def confidential_file_response(
    file_handle,
    *,
    filename: str,
    content_type: str,
    as_attachment: bool = True,
) -> FileResponse:
    safe_name = safe_content_disposition_filename(filename)
    response = FileResponse(
        file_handle,
        as_attachment=as_attachment,
        filename=safe_name,
        content_type=content_type or "application/octet-stream",
    )
    return apply_confidential_headers(response)


def extension_matches_kind(filename: str, content_type: str) -> bool:
    """True when the normalized extension is empty or matches the sniffed kind."""
    allowed = KIND_EXTENSIONS.get(content_type)
    if not allowed:
        return False
    ext = Path(filename or "").suffix.lower()
    if not ext:
        return True
    return ext in allowed
