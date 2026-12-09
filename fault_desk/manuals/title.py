"""Derive a stable manual title from the PDF — not free-text nicknames."""

from __future__ import annotations

import re
from pathlib import Path

_JUNK = frozenset(
    {
        "",
        "untitled",
        "unknown",
        "document",
        "microsoft word",
    }
)


def derive_manual_title(pdf_path: Path) -> str:
    """Prefer embedded PDF metadata title; otherwise the file name (stem)."""
    from_filename = _clean_title(pdf_path.stem)
    meta_title = _read_pdf_metadata_title(pdf_path)
    if meta_title and not _is_junk(meta_title):
        return meta_title
    return from_filename or pdf_path.name


def _read_pdf_metadata_title(pdf_path: Path) -> str | None:
    try:
        import pymupdf
    except ImportError:
        return None
    try:
        document = pymupdf.open(pdf_path)
    except (OSError, RuntimeError):
        return None
    try:
        raw = (document.metadata or {}).get("title") or ""
    finally:
        document.close()
    cleaned = _clean_title(raw)
    return cleaned if cleaned else None


def _clean_title(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"\s+", " ", text)
    if text.lower().endswith(".pdf"):
        text = text[:-4].strip()
    return text


def _is_junk(title: str) -> bool:
    lowered = title.lower().strip()
    if lowered in _JUNK:
        return True
    if len(lowered) < 2:
        return True
    return False