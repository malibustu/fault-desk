"""Manual library pages (sidebar layout)."""

from __future__ import annotations

import html
import urllib.parse
from http import HTTPStatus

from fault_desk.asks.library_store import LibraryAskStore
from fault_desk.config import DeskConfig
from fault_desk.manuals.bulk_import import format_bulk_summary, import_uploaded_bytes
from fault_desk.manuals.reader_format import format_page_for_reader
from fault_desk.manuals.store import ManualStore
from fault_desk.products import add_product_tag, normalize_product_tag, product_options_html
from fault_desk.rag.ask import AskError, ask_manual_library
from fault_desk.web.multipart import file_parts
from fault_desk.manuals.embed_index import try_index_manual
from fault_desk.rag.manual_retrieval import plan_manual_retrieval
from fault_desk.web.render import render_library_chat_thread, render_retrieval_preview
from fault_desk.web.http_response import HttpResponse
from fault_desk.web.dashboard import action_tile, dash_panel, page_hero, stat_card
from fault_desk.web.sidebar import (
    SidebarFocus,
    UNCATEGORISED_LABEL,
    manual_move_form_html,
    render_desk_page,
    slug_to_label,
    slug_to_product_filter,
    tag_edit_form_html,
    tag_to_slug,
)


def manuals_home(cfg: DeskConfig, *, query: str | None, message: str | None) -> HttpResponse:
    from fault_desk.web.sidebar import load_manual_tree

    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        docs = store.list_documents()
        doc_count = len(docs)
        uncategorised = sum(1 for d in docs if not d.product_tag)
        hits = store.search(query, limit=30) if query else []
    finally:
        store.close()
    _, tag_names = load_manual_tree(cfg)
    hit_lines = []
    for hit in hits:
        link = f"/manuals/read/{html.escape(hit.manual_id)}?page={hit.page_number}&q={urllib.parse.quote(query or '')}"
        hit_lines.append(
            f'<li><a href="{link}"><strong>{html.escape(hit.title)}</strong></a> '
            f"p.{hit.page_number} — {html.escape(hit.snippet[:180])}</li>"
        )
    search_block = (
        f'<div class="in-doc-hits"><h2>Search hits</h2><ul>{"".join(hit_lines)}</ul></div>'
        if query and hit_lines
        else ('<p class="meta">No hits.</p>' if query else "")
    )
    hero = page_hero(
        eyebrow="Manuals",
        title="Library",
        subtitle="Browse by tag in the sidebar, drag manuals between groups, or upload PDFs to sort later.",
    )
    stats = (
        stat_card(label="Manuals", value=str(doc_count), detail="Imported PDFs")
        + stat_card(label="Tags", value=str(len(tag_names)), detail="Product groups")
        + stat_card(label="Uncategorised", value=str(uncategorised), detail="Need a tag", href="/manuals/tags/uncategorised")
    )
    upload_panel = dash_panel(
        title="Upload PDFs",
        body=f"""<p class="meta">Imports as uncategorised. Drag to a tag in the sidebar or edit on the tag page.</p>
<form class="form-panel dash-form" method="post" action="/manuals/import" enctype="multipart/form-data">
  <label>PDF files <input type="file" name="pdf" accept=".pdf" multiple required></label>
  <button class="btn btn-primary" type="submit">Import</button>
</form>""",
    )
    manage_panel = dash_panel(
        title="Tags & search",
        body=f"""<form class="form-panel dash-form" method="post" action="/manuals/tags/add">
  <label>New tag / group <input type="text" name="product_tag" required placeholder="e.g. xt_via"></label>
  <button class="btn btn-secondary" type="submit">Add tag</button>
</form>
<form class="form-panel dash-form" method="get" action="/manuals">
  <label>Search all manuals <input type="text" name="q" value="{html.escape(query or '')}"></label>
  <button class="btn btn-primary" type="submit">Search</button>
</form>
{search_block}
<div class="action-tiles" style="margin-top:0.75rem">
{action_tile(title="Ask library", description="Ollama answers with manual citations.", href="/manuals/ask", button="Open")}
</div>""",
    )
    content = f"{hero}<div class=\"stat-grid\">{stats}</div><div class=\"dash-columns\">{upload_panel}{manage_panel}</div>"
    focus = SidebarFocus(section="manuals")
    return HttpResponse.html(render_desk_page(cfg, "Manuals", content, focus, message=message))


def manuals_import(
    cfg: DeskConfig,
    fields: dict[str, str],
    files: dict[str, tuple[str, bytes]],
) -> HttpResponse:
    uploads = file_parts(files, "pdf")
    if not uploads:
        return HttpResponse.redirect("/manuals?msg=" + urllib.parse.quote("No PDF selected"))
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        report = import_uploaded_bytes(store, uploads, product_tag=None)
        for row in report.rows:
            if row.ok and row.manual_id:
                try_index_manual(cfg, store, row.manual_id)
        msg = format_bulk_summary(report)
    finally:
        store.close()
    return HttpResponse.redirect("/manuals?msg=" + urllib.parse.quote(msg))


def manuals_add_tag(cfg: DeskConfig, fields: dict[str, str]) -> HttpResponse:
    raw = (fields.get("product_tag") or "").strip()
    if not raw or cfg.config_file is None:
        return HttpResponse.redirect("/manuals?msg=" + urllib.parse.quote("Tag required"))
    try:
        add_product_tag(cfg.config_file, raw)
    except ValueError as exc:
        return HttpResponse.redirect("/manuals?msg=" + urllib.parse.quote(str(exc)))
    return HttpResponse.redirect("/manuals?msg=" + urllib.parse.quote(f"Added tag {normalize_product_tag(raw)}"))


def manuals_tag_page(cfg: DeskConfig, tag_slug: str, message: str | None) -> HttpResponse:
    product_filter = slug_to_product_filter(tag_slug)
    label = slug_to_label(tag_slug)
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        docs = store.list_documents_filtered(product_tag=product_filter, sort="title", order="asc")
        in_use = store.distinct_product_tags()
    finally:
        store.close()
    filter_tags = _merged_tags(cfg.product_tags, in_use)
    return_to = f"/manuals/tags/{urllib.parse.quote(tag_slug, safe='')}"
    rows: list[str] = []
    for doc in docs:
        read_link = f"/manuals/read/{html.escape(doc.id)}"
        move_form = manual_move_form_html(
            doc.id,
            filter_tags,
            doc.product_tag,
            return_to=return_to,
        )
        rows.append(
            f'<li class="manual-tag-row"><a href="{read_link}">{html.escape(doc.title)}</a> '
            f'<span class="meta">{doc.page_count} pages</span>{move_form}</li>'
        )
    content = f"""<h1>{html.escape(label)}</h1>
<p class="meta">{len(docs)} manual(s). Drag from sidebar or use Move on each row.</p>
<ul class="tag-page-list">{"".join(rows) if rows else "<li>No manuals in this tag yet.</li>"}</ul>"""
    focus = SidebarFocus(section="manuals", tag_slug=tag_slug)
    return HttpResponse.html(render_desk_page(cfg, label, content, focus, message=message))


def manuals_ask_page(
    cfg: DeskConfig,
    message: str | None,
    *,
    preview_query: str | None = None,
    product_filter: str | None = None,
) -> HttpResponse:
    library = LibraryAskStore(cfg.db_path)
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        records = library.list_chronological()
        embed_pages, embed_manuals = store.embedding_index_stats()
    finally:
        library.close()
        store.close()
    chat_html = render_library_chat_thread(records)
    product_opts = product_options_html(
        cfg.product_tags,
        blank_label="All products",
        selected=product_filter,
    )
    question_value = html.escape(preview_query or "")
    preview_html = ""
    if preview_query and preview_query.strip():
        store = ManualStore(cfg.db_path, cfg.manuals_dir)
        try:
            hits = plan_manual_retrieval(
                preview_query.strip(),
                store,
                cfg=cfg,
                product_tag=product_filter or None,
            )
        finally:
            store.close()
        preview_html = render_retrieval_preview(hits, embed_model=cfg.ollama_embed_model)
    index_line = (
        f"Semantic index: {embed_pages} page(s) across {embed_manuals} manual(s) "
        f"({html.escape(cfg.ollama_embed_model)}). "
        f"Rebuild: <span class=\"mono\">python3 -m fault_desk manual embed-all</span>"
    )
    content = f"""<h1>Ask the manual library</h1>
<p class="meta">Local Ollama chat: {html.escape(cfg.ollama_model)}. Evidence-first — citations only from retrieved pages.</p>
<p class="meta">{index_line}</p>
{chat_html}
<form class="form-panel" method="get" action="/manuals/ask">
  <label>Question <textarea name="question" required>{question_value}</textarea></label>
  <label>Limit to tag (optional) <select name="product_tag">{product_opts}</select></label>
  <div class="toolbar">
    <button class="btn btn-secondary" type="submit" name="preview" value="1">Preview evidence</button>
  </div>
</form>
{preview_html}
<form class="form-panel" method="post" action="/manuals/ask">
  <p class="meta">Preview first if you want to see which manual pages Ollama will see. Ask uses the same retrieval.</p>
  <label>Question <textarea name="question" required>{question_value}</textarea></label>
  <label>Limit to tag (optional) <select name="product_tag">{product_opts}</select></label>
  <button class="btn btn-primary" type="submit">Ask with evidence</button>
</form>"""
    focus = SidebarFocus(section="manuals")
    return HttpResponse.html(render_desk_page(cfg, "Manual Q&A", content, focus, message=message))


def manuals_ask_submit(cfg: DeskConfig, fields: dict[str, str]) -> HttpResponse:
    question = (fields.get("question") or "").strip()
    if not question:
        return HttpResponse.redirect("/manuals/ask?msg=" + urllib.parse.quote("Question required"))
    product = _empty_optional(fields.get("product_tag"))
    manuals = ManualStore(cfg.db_path, cfg.manuals_dir)
    library = LibraryAskStore(cfg.db_path)
    try:
        answer, chunks = ask_manual_library(
            cfg,
            question,
            manual_store=manuals,
            product_tag=product,
        )
        library.save(answer, chunks, product_scope=product)
    except AskError as exc:
        return HttpResponse.redirect("/manuals/ask?msg=" + urllib.parse.quote(str(exc)))
    finally:
        library.close()
        manuals.close()
    return HttpResponse.redirect(
        "/manuals/ask?msg=" + urllib.parse.quote("Answer ready") + "#chat"
    )


def manual_set_tag(cfg: DeskConfig, manual_id: str, fields: dict[str, str]) -> HttpResponse:
    new_raw = (fields.get("product_tag_new") or "").strip()
    chosen = (fields.get("product_tag") or "").strip()
    tag = new_raw if new_raw else chosen
    if tag:
        tag = normalize_product_tag(tag)
        if cfg.config_file is not None:
            try:
                add_product_tag(cfg.config_file, tag)
            except ValueError:
                pass
    else:
        tag = ""
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        updated = store.update_product_tag(manual_id, tag or None)
    finally:
        store.close()
    if updated is None:
        return HttpResponse.html(_not_found_page(), status=HTTPStatus.NOT_FOUND)
    return_to = (fields.get("return_to") or "/manuals").strip()
    if not return_to.startswith("/"):
        return_to = "/manuals"
    return HttpResponse.redirect(
        return_to + "?msg=" + urllib.parse.quote(f"Updated tag for {updated.title}")
    )


def manual_read(
    cfg: DeskConfig,
    manual_id: str,
    *,
    page_q: str | None,
    anchor_page: str | None,
) -> HttpResponse:
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        doc = store.get_document(manual_id)
        if doc is None:
            return HttpResponse.html(_not_found_page(), status=HTTPStatus.NOT_FOUND)
        pages = store.list_page_numbers(manual_id)
        if not pages:
            pages = list(range(1, doc.page_count + 1))
        in_use = store.distinct_product_tags()
        filter_tags = _merged_tags(cfg.product_tags, in_use)
        in_doc_hits = store.search_in_manual(manual_id, page_q or "", limit=20) if page_q else []
        sections: list[str] = []
        jump_links: list[str] = []
        for page_no in pages:
            body = store.page_excerpt(manual_id, page_no, max_chars=40000)
            sections.append(
                f'<section id="page-{page_no}" class="reader-page">'
                f'<h2 class="reader-page-label">Page {page_no}</h2>'
                f"{format_page_for_reader(body, page_q)}</section>"
            )
            jump_links.append(f'<a href="#page-{page_no}">p.{page_no}</a>')
    finally:
        store.close()

    return_to = f"/manuals/read/{html.escape(manual_id)}"
    tag_form = tag_edit_form_html(
        manual_id,
        filter_tags,
        doc.product_tag,
        return_to=return_to,
    )
    hit_block = ""
    if page_q:
        if in_doc_hits:
            items = []
            for hit in in_doc_hits:
                items.append(
                    f'<li><a href="#page-{hit.page_number}">Page {hit.page_number}</a> — '
                    f"{html.escape(hit.snippet[:120])}</li>"
                )
            hit_block = f'<div class="in-doc-hits"><strong>Matches</strong><ul>{"".join(items)}</ul></div>'
        else:
            hit_block = '<p class="meta">No matches in this manual.</p>'
    anchor_note = ""
    if anchor_page:
        anchor_note = f'<p class="meta"><a href="#page-{html.escape(anchor_page)}">Jump to page {html.escape(anchor_page)}</a></p>'

    content = f"""<h1>{html.escape(doc.title)}</h1>
{tag_form}
<form class="form-panel" method="get" action="/manuals/read/{html.escape(manual_id)}">
  <label>Search in this manual <input type="text" name="q" value="{html.escape(page_q or '')}"></label>
  <button class="btn btn-primary" type="submit">Find</button>
</form>
{hit_block}
{anchor_note}
<div class="reader-layout">
  <nav class="reader-jump" aria-label="Pages">{"".join(jump_links)}</nav>
  <div class="reader-scroll">{"".join(sections)}</div>
</div>"""
    focus = SidebarFocus(
        section="manuals",
        tag_slug=tag_to_slug(doc.product_tag),
        manual_id=manual_id,
    )
    return HttpResponse.html(render_desk_page(cfg, doc.title, content, focus))


def _empty_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _merged_tags(configured: tuple[str, ...], in_use: list[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    merged: list[str] = []
    for tag in list(configured) + in_use:
        if tag and tag not in seen:
            seen.add(tag)
            merged.append(tag)
    return tuple(sorted(merged, key=str.lower))


def _not_found_page() -> str:
    from fault_desk.web.layout import page

    return page("Not found", "<p>Not found.</p>", nav="support")