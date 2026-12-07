"""Pull plain text from PDF pages — one blob per page for search."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

_MAX_PAGE_CHARS = 80_000


class ManualExtractError(Exception):
    """PDF could not be read."""


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


def extract_pages(pdf_path: Path) -> list[PageText]:
    try:
        import pymupdf
    except ImportError as exc:
        raise ManualExtractError("Install pymupdf: make setup") from exc

    if not pdf_path.is_file():
        raise ManualExtractError(f"Not a file: {pdf_path}")
    try:
        document = pymupdf.open(pdf_path)
    except (OSError, RuntimeError) as exc:
        raise ManualExtractError(f"Could not open PDF: {pdf_path}") from exc

    pages: list[PageText] = []
    try:
        for index in range(document.page_count):
            page = document.load_page(index)
            raw = page.get_text("text") or ""
            text = _normalise(raw)
            if len(text) > _MAX_PAGE_CHARS:
                text = text[:_MAX_PAGE_CHARS]
            pages.append(PageText(page_number=index + 1, text=text))
    finally:
        document.close()
    return pages


def _normalise(text: str) -> str:
    lines = [line.rstrip() for line in text.splitlines()]
    collapsed = "\n".join(line for line in lines if line)
    return collapsed.strip()