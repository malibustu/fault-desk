"""Application sidebar: Tickets + expandable manual tree."""

from __future__ import annotations

import html
import urllib.parse
from dataclasses import dataclass

from fault_desk.config import DeskConfig
from fault_desk.manuals.models import ManualDocument
from fault_desk.manuals.store import ManualStore
from fault_desk.products import product_options_html


UNCATEGORISED_SLUG = "uncategorised"
UNCATEGORISED_LABEL = "(uncategorised)"


@dataclass(frozen=True)
class SidebarFocus:
    """Which nav item is active."""

    section: str = "support"
    tag_slug: str | None = None
    manual_id: str | None = None


def tag_to_slug(product_tag: str | None) -> str:
    if not product_tag:
        return UNCATEGORISED_SLUG
    return urllib.parse.quote(product_tag, safe="")


def slug_to_label(slug: str) -> str:
    if slug == UNCATEGORISED_SLUG:
        return UNCATEGORISED_LABEL
    return urllib.parse.unquote(slug)


def slug_to_product_filter(slug: str) -> str | None:
    """Return product tag or __none__ sentinel for store filter."""
    if slug == UNCATEGORISED_SLUG:
        return "__none__"
    return urllib.parse.unquote(slug)


def build_sidebar_html(
    cfg: DeskConfig,
    focus: SidebarFocus,
    *,
    grouped: dict[str, list[ManualDocument]] | None = None,
    all_tags: tuple[str, ...] | None = None,
) -> str:
    if grouped is None or all_tags is None:
        grouped, all_tags = load_manual_tree(cfg)
    tickets_active = "active" if focus.section == "support" else ""
    manuals_active = "active" if focus.section == "manuals" else ""
    tag_blocks: list[str] = []
    for tag in all_tags:
        label = tag if tag != UNCATEGORISED_LABEL else UNCATEGORISED_LABEL
        slug = tag_to_slug(None if tag == UNCATEGORISED_LABEL else tag)
        tag_active = "active" if focus.tag_slug == slug else ""
        docs = grouped.get(tag, [])
        manual_items: list[str] = []
        for doc in docs:
            man_active = "active" if focus.manual_id == doc.id else ""
            manual_items.append(
                f'<li class="sidebar-manual {man_active}" draggable="true" '
                f'data-manual-id="{html.escape(doc.id)}">'
                f'<a href="/manuals/read/{html.escape(doc.id)}">{html.escape(doc.title)}</a></li>'
            )
        drop = (
            f'<li class="tag-drop-zone" data-tag-slug="{html.escape(slug)}" '
            f'data-tag-label="{html.escape(label)}">'
            f'<span class="meta">Drop manual here</span></li>'
        )
        open_attr = " open" if focus.tag_slug == slug else ""
        tag_blocks.append(
            f'<details class="sidebar-tag"{open_attr}>'
            f'<summary class="sidebar-tag-summary tag-drop-zone {tag_active}" '
            f'data-tag-slug="{html.escape(slug)}" data-tag-label="{html.escape(label)}">'
            f'<a class="tag-link" href="/manuals/tags/{html.escape(slug)}">{html.escape(label)}</a> '
            f'<span class="meta">({len(docs)})</span></summary>'
            f'<ul class="sidebar-manual-list">{"".join(manual_items)}{drop}</ul>'
            f"</details>"
        )

    manuals_open = " open" if focus.section == "manuals" else ""
    return f"""<nav class="sidebar-nav" aria-label="Desk">
  <a class="sidebar-brand" href="/">Fault Desk</a>
  <span class="sidebar-brand-sub">Engineering support</span>
  <a class="sidebar-item {tickets_active}" href="/">Dashboard</a>
  <details class="sidebar-manuals-root"{manuals_open}>
    <summary class="sidebar-item {manuals_active}">Manuals</summary>
    <div class="sidebar-manuals-inner">
      <a class="sidebar-subitem" href="/manuals">Library home</a>
      <a class="sidebar-subitem" href="/manuals/ask">Ask library</a>
      <div class="sidebar-tag-tree">{"".join(tag_blocks)}</div>
    </div>
  </details>
  <a class="sidebar-item sidebar-admin-link" href="/admin">Admin</a>
</nav>"""


def load_manual_tree(cfg: DeskConfig) -> tuple[dict[str, list[ManualDocument]], tuple[str, ...]]:
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        docs = store.list_documents_sorted()
        in_use = store.distinct_product_tags()
    finally:
        store.close()
    configured = list(cfg.product_tags)
    tag_order: list[str] = []
    seen: set[str] = set()
    for tag in configured:
        if tag not in seen:
            seen.add(tag)
            tag_order.append(tag)
    for tag in in_use:
        if tag and tag not in seen:
            seen.add(tag)
            tag_order.append(tag)
    if UNCATEGORISED_LABEL not in tag_order:
        tag_order.append(UNCATEGORISED_LABEL)

    grouped: dict[str, list[ManualDocument]] = {t: [] for t in tag_order}
    for doc in docs:
        key = doc.product_tag if doc.product_tag else UNCATEGORISED_LABEL
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(doc)
    for key in grouped:
        grouped[key].sort(key=lambda d: d.title.lower())
    return grouped, tuple(tag_order)


def render_desk_page(
    cfg: DeskConfig,
    title: str,
    body: str,
    focus: SidebarFocus,
    *,
    message: str | None = None,
) -> str:
    from fault_desk.web.layout import page

    grouped, all_tags = load_manual_tree(cfg)
    sidebar = build_sidebar_html(cfg, focus, grouped=grouped, all_tags=all_tags)
    return page(title, body, message=message, sidebar=sidebar)


def tag_edit_form_html(
    manual_id: str,
    filter_tags: tuple[str, ...],
    current_tag: str | None,
    *,
    return_to: str,
) -> str:
    tag_select = product_options_html(
        filter_tags,
        blank_label=UNCATEGORISED_LABEL,
        selected=current_tag or "",
    )
    return f"""<form class="tag-form tag-form-prominent" method="post" action="/manuals/{html.escape(manual_id)}/tag">
  <input type="hidden" name="return_to" value="{html.escape(return_to)}">
  <label>Product tag
    <select name="product_tag">{tag_select}</select>
  </label>
  <label>Or new tag <input type="text" name="product_tag_new" placeholder="new_tag"></label>
  <button class="btn btn-primary" type="submit">Save tag</button>
</form>"""


def manual_move_form_html(
    manual_id: str,
    filter_tags: tuple[str, ...],
    current_tag: str | None,
    *,
    return_to: str,
) -> str:
    tag_select = product_options_html(
        filter_tags,
        blank_label=UNCATEGORISED_LABEL,
        selected=current_tag or "",
    )
    return f"""<form class="tag-form tag-form-inline" method="post" action="/manuals/{html.escape(manual_id)}/tag">
  <input type="hidden" name="return_to" value="{html.escape(return_to)}">
  <select name="product_tag" aria-label="Move to tag">{tag_select}</select>
  <input type="text" name="product_tag_new" placeholder="new tag" size="8">
  <button class="btn btn-secondary" type="submit">Move</button>
</form>"""