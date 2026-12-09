"""Turn extracted PDF text into readable HTML with optional search highlights."""

from __future__ import annotations

import html
import re


def format_page_for_reader(text: str, highlight_query: str | None = None) -> str:
    if not text.strip():
        return '<p class="meta">(No text on this page.)</p>'
    safe = html.escape(text)
    paragraphs = _split_paragraphs(safe)
    blocks = []
    for para in paragraphs:
        body = _highlight_terms(para, highlight_query)
        blocks.append(f"<p>{body}</p>")
    return "\n".join(blocks)


def _split_paragraphs(escaped_text: str) -> list[str]:
    raw_parts = re.split(r"\n\s*\n+", escaped_text)
    paragraphs: list[str] = []
    for part in raw_parts:
        collapsed = re.sub(r"[ \t]+\n", "\n", part.strip())
        collapsed = re.sub(r"\n{3,}", "\n\n", collapsed)
        line_joined = collapsed.replace("\n", "<br>")
        if line_joined:
            paragraphs.append(line_joined)
    if not paragraphs and escaped_text.strip():
        paragraphs.append(escaped_text.replace("\n", "<br>"))
    return paragraphs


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