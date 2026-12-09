"""Configurable product tags for manuals, logs, and UI grouping."""

from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_PRODUCT_TAGS: tuple[str, ...] = (
    "xt_via",
    "live_production",
    "xsquare",
    "ipdirector",
    "evs",
    "map",
)

_TAG_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


def normalize_product_tag(raw: str) -> str:
    text = raw.strip().lower().replace("-", "_").replace(" ", "_")
    text = re.sub(r"_+", "_", text)
    return text


def parse_product_tags(raw: object | None) -> tuple[str, ...]:
    if not isinstance(raw, list):
        return DEFAULT_PRODUCT_TAGS
    tags: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        tag = normalize_product_tag(item)
        if tag and _TAG_RE.match(tag) and tag not in tags:
            tags.append(tag)
    return tuple(tags) if tags else DEFAULT_PRODUCT_TAGS


def add_product_tag(config_path: Path, raw: str) -> tuple[str, ...]:
    tag = normalize_product_tag(raw)
    if not tag or not _TAG_RE.match(tag):
        raise ValueError("Product tag must be 1–32 chars: letters, digits, underscore.")
    path = config_path.resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    tags = list(parse_product_tags(data.get("product_tags")))
    if tag not in tags:
        tags.append(tag)
        tags.sort()
    data["product_tags"] = tags
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return tuple(tags)


def product_options_html(
    tags: tuple[str, ...],
    *,
    blank_label: str | None = "(none)",
    selected: str | None = None,
) -> str:
    options = []
    if blank_label is not None:
        sel = " selected" if selected in (None, "") else ""
        options.append(f'<option value=""{sel}>{html_escape(blank_label)}</option>')
    for tag in tags:
        sel = " selected" if selected == tag else ""
        options.append(
            f'<option value="{html_escape(tag)}"{sel}>{html_escape(tag)}</option>'
        )
    return "\n".join(options)


def html_escape(text: str) -> str:
    import html

    return html.escape(text)