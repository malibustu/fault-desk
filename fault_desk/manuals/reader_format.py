"""Turn extracted PDF text into readable HTML with optional search highlights."""

from __future__ import annotations

import html
import re

_HEADING_NUM = re.compile(r"^(\d+(?:\.\d+){0,4})\s+(.+)$")
_CHAPTER = re.compile(r"^(chapter|section|appendix|part)\s+[\dIVXLC]+", re.IGNORECASE)
_BULLET = re.compile(r"^([\u2022\u2013\u2014\-*]|\d+[\).\]]|[a-z][\).\]])\s+(.+)$", re.IGNORECASE)


def format_page_for_reader(text: str, highlight_query: str | None = None) -> str:
    if not text.strip():
        return '<p class="meta">(No text on this page.)</p>'
    lines = text.splitlines()
    blocks: list[str] = []
    paragraph_lines: list[str] = []
    list_items: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph_lines:
            return
        joined = " ".join(line.strip() for line in paragraph_lines if line.strip())
        paragraph_lines.clear()
        if not joined:
            return
        safe = html.escape(joined)
        blocks.append(f"<p>{_highlight_terms(safe, highlight_query)}</p>")

    def flush_list() -> None:
        if not list_items:
            return
        items_html = "".join(f"<li>{item}</li>" for item in list_items)
        list_items.clear()
        blocks.append(f"<ul class='reader-list'>{items_html}</ul>")

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            flush_list()
            continue
        if _looks_like_heading(stripped):
            flush_paragraph()
            flush_list()
            safe = html.escape(stripped)
            level = _heading_level(stripped)
            tag = "h2" if level <= 2 else "h3"
            blocks.append(f"<{tag} class='reader-heading'>{_highlight_terms(safe, highlight_query)}</{tag}>")
            continue
        bullet = _BULLET.match(stripped)
        if bullet:
            flush_paragraph()
            body = html.escape(bullet.group(2).strip())
            list_items.append(_highlight_terms(body, highlight_query))
            continue
        if list_items:
            flush_list()
        paragraph_lines.append(stripped)

    flush_paragraph()
    flush_list()
    return "\n".join(blocks) if blocks else '<p class="meta">(No text on this page.)</p>'


def _looks_like_heading(line: str) -> bool:
    if _CHAPTER.match(line):
        return True
    if _HEADING_NUM.match(line):
        tail = _HEADING_NUM.match(line).group(2)  # type: ignore[union-attr]
        return len(tail) < 120
    if len(line) > 90:
        return False
    if line.endswith(".") and not line.isupper():
        return False
    if line.isupper() and re.search(r"[A-Z]", line):
        letters = [c for c in line if c.isalpha()]
        return len(letters) >= 3
    return False


def _heading_level(line: str) -> int:
    num = _HEADING_NUM.match(line)
    if num:
        depth = num.group(1).count(".") + 1
        return min(depth, 3)
    if line.isupper():
        return 2
    return 3


def _highlight_terms(escaped_html: str, query: str | None) -> str:
    if not query or not query.strip():
        return escaped_html
    tokens = re.findall(r"[\w][\w.-]*", query, flags=re.UNICODE)
    if not tokens:
        return escaped_html
    result = escaped_html
    for token in sorted(set(tokens), key=len, reverse=True):
        if len(token) < 2 and not token.isdigit():
            continue
        pattern = re.compile(re.escape(token), re.IGNORECASE)
        result = pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", result)
    return result