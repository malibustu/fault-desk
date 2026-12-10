"""HTTP routes for engineering desk + admin UI."""

from __future__ import annotations

import html
import tempfile
import urllib.parse
from http import HTTPStatus
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.asks.library_store import LibraryAskStore
from fault_desk.asks.store import AskStore
from fault_desk.config import DeskConfig
from fault_desk.doctor import format_report, run_checks
from fault_desk.manuals.reader_format import format_page_for_reader
from fault_desk.manuals.store import ManualStore
from fault_desk.products import normalize_product_tag
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.rag.ask import AskError, ask_manual_library, ask_ticket
from fault_desk.servicenow import incident_url
from fault_desk.servicenow_work_note import format_work_note
from fault_desk.tickets.models import Ticket
from fault_desk.tickets.resolve import resolve_ticket_id
from fault_desk.products import add_product_tag, product_options_html
from fault_desk.tickets.store import TicketStore
from fault_desk.web.http_response import HttpResponse
from fault_desk.web.layout import page
from fault_desk.web.dashboard import (
    dash_panel,
    dash_rule,
    evs_home_header,
    guide_list,
    stat_card,
    status_pill,
)
from fault_desk.web.sidebar import SidebarFocus, load_manual_tree, render_desk_page
from fault_desk.web import manuals_handlers as manuals
from fault_desk.tickets.models import TicketStatus
from fault_desk.manuals.bulk_import import format_bulk_summary, import_uploaded_bytes
from fault_desk.manuals.embed_index import try_index_manual
from fault_desk.web.multipart import file_parts, first_file, parse_multipart
from fault_desk.web.render import render_chat_thread, render_library_chat_thread
from fault_desk.web.static_files import try_static_response


def dispatch(
    cfg: DeskConfig,
    method: str,
    path: str,
    query: str,
    headers: dict[str, str],
    body: bytes,
) -> HttpResponse:
    params = urllib.parse.parse_qs(query)
    message = _first(params, "msg")
    parts = [p for p in path.split("/") if p]

    static = try_static_response(path)
    if static is not None:
        return static

    if path == "/" or path == "":
        if method != "GET":
            return HttpResponse.html(_method_not_allowed(), status=HTTPStatus.METHOD_NOT_ALLOWED)
        return _ticket_list(cfg, message)

    if parts == ["tickets", "new"]:
        if method == "GET":
            return _ticket_new_form(cfg)
        if method == "POST":
            fields, _ = _form_body(headers, body)
            return _ticket_create(cfg, fields)
        return HttpResponse.html(_method_not_allowed(), status=HTTPStatus.METHOD_NOT_ALLOWED)

    if len(parts) >= 2 and parts[0] == "tickets":
        slug = parts[1]
        if len(parts) == 2:
            if method == "GET":
                return _ticket_detail(cfg, slug, message)
            return HttpResponse.html(_method_not_allowed(), status=HTTPStatus.METHOD_NOT_ALLOWED)
        action = parts[2]
        if action == "attach" and method == "POST":
            fields, files = _form_body(headers, body)
            return _ticket_attach(cfg, slug, fields, files)
        if action == "ask" and method == "POST":
            fields, _ = _form_body(headers, body)
            return _ticket_ask(cfg, slug, fields)
        if action == "work-note" and method == "GET":
            return _ticket_work_note(cfg, slug)

    if parts and parts[0] == "manuals":
        message = _first(params, "msg") or message
        if len(parts) == 1 and method == "GET":
            return manuals.manuals_home(cfg, query=_first(params, "q"), message=message)
        if parts == ["manuals", "import"] and method == "POST":
            fields, files = _form_body(headers, body)
            return manuals.manuals_import(cfg, fields, files)
        if parts == ["manuals", "tags", "add"] and method == "POST":
            fields, _ = _form_body(headers, body)
            return manuals.manuals_add_tag(cfg, fields)
        if len(parts) == 3 and parts[1] == "tags" and method == "GET":
            return manuals.manuals_tag_page(cfg, parts[2], message=message)
        if parts == ["manuals", "ask"]:
            if method == "GET":
                preview_q = _first(params, "question") or _first(params, "q")
                if _first(params, "preview") != "1":
                    preview_q = None
                return manuals.manuals_ask_page(
                    cfg,
                    message,
                    preview_query=preview_q,
                    product_filter=_first(params, "product_tag"),
                )
            if method == "POST":
                fields, _ = _form_body(headers, body)
                return manuals.manuals_ask_submit(cfg, fields)
        if len(parts) == 3 and parts[1] == "read" and method == "GET":
            page_q = _first(params, "q")
            anchor = _first(params, "page")
            return manuals.manual_read(
                cfg,
                parts[2],
                page_q=page_q,
                anchor_page=anchor,
            )
        if len(parts) == 3 and parts[2] == "tag" and method == "POST":
            fields, _ = _form_body(headers, body)
            return manuals.manual_set_tag(cfg, parts[1], fields)
        return HttpResponse.html(_method_not_allowed(), status=HTTPStatus.METHOD_NOT_ALLOWED)

    if parts and parts[0] == "admin":
        if not _admin_authorized(cfg, headers):
            if parts == ["admin"] and method == "GET":
                return _admin_login_form(cfg)
            if parts == ["admin", "login"] and method == "POST":
                fields, _ = _form_body(headers, body)
                return _admin_login(cfg, fields)
            return HttpResponse.html(_admin_denied(), status=HTTPStatus.FORBIDDEN)
        if parts == ["admin"] and method == "GET":
            return _admin_home(cfg, _first(params, "msg"))
        if parts == ["admin", "doctor"] and method == "GET":
            return _admin_doctor(cfg)
        if parts == ["admin", "manual", "import"] and method == "POST":
            fields, files = _form_body(headers, body)
            return _admin_manual_import(cfg, fields, files)
        if parts == ["admin", "products", "add"] and method == "POST":
            fields, _ = _form_body(headers, body)
            return _admin_add_product(cfg, fields)
        if len(parts) == 4 and parts[1] == "tickets" and parts[3] == "share" and method == "POST":
            return _admin_share(cfg, parts[2], headers)
        if len(parts) == 4 and parts[1] == "tickets" and parts[3] == "reindex" and method == "POST":
            return _admin_reindex(cfg, parts[2])

    return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)


def _desk_html(
    cfg: DeskConfig,
    title: str,
    body: str,
    focus: SidebarFocus,
    *,
    message: str | None = None,
) -> str:
    return render_desk_page(cfg, title, body, focus, message=message)


def _ticket_list(cfg: DeskConfig, message: str | None) -> HttpResponse:
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    manuals = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        rows = tickets.list_all()
        manual_count = len(manuals.list_documents())
        _, tag_names = load_manual_tree(cfg)
        tag_count = len(tag_names)
    finally:
        manuals.close()
        tickets.close()
    open_count = sum(1 for t in rows if t.status != TicketStatus.CLOSED)
    body_rows = []
    for ticket in rows[:12]:
        ref = html.escape(ticket.desk_ref or "")
        link = html.escape(_ticket_path(ticket))
        title = html.escape(ticket.title)
        inc = html.escape(ticket.servicenow_inc or "—")
        pill = status_pill(ticket.status.value)
        body_rows.append(
            f"<tr><td><a href=\"{link}\">{ref}</a></td>"
            f"<td>{title}</td><td>{inc}</td><td>{pill}</td></tr>"
        )
    table = (
        '<table class="data"><thead><tr><th>Desk ref</th><th>Title</th><th>INC</th><th>Status</th></tr></thead>'
        f'<tbody>{"".join(body_rows) if body_rows else "<tr><td colspan=4>No tickets yet — create one below.</td></tr>"}</tbody></table>'
    )
    header = evs_home_header(
        title="Fault Desk",
        subtitle=(
            "Local GUI for engineering investigations, manual library search, and log evidence. "
            "Use the sidebar to navigate — hypotheses use Ollama on this machine only."
        ),
    )
    stats = (
        stat_card(
            label="Manuals in library",
            value=str(manual_count),
            href="/manuals",
        )
        + stat_card(label="Open tickets", value=str(open_count), detail=f"{len(rows)} total")
        + stat_card(label="Product tags", value=str(tag_count), href="/manuals")
    )
    nav_help = guide_list(
        [
            ("Home", "this overview and recent tickets."),
            (
                "Manuals",
                "import PDFs (uncategorised first), drag between tags, read, and "
                '<a href="/manuals/ask">ask the library</a> with citations.',
            ),
            ("Admin", '<a href="/admin">doctor</a> and pilot maintenance.'),
        ]
    )
    recent = dash_panel(
        title="Recent tickets",
        body=(
            f'<div class="toolbar"><a class="btn btn-primary" href="/tickets/new">New ticket</a></div>{table}'
        ),
        footer=f'Model: <span class="mono">{html.escape(cfg.ollama_model)}</span>',
    )
    content = (
        f"{header}<div class=\"stat-grid evs-stats\">{stats}</div>{dash_rule()}{nav_help}{recent}"
    )
    return HttpResponse.html(
        _desk_html(cfg, "Home", content, SidebarFocus(section="support"), message=message)
    )


def _ticket_new_form(cfg: DeskConfig) -> HttpResponse:
    content = """<h1>New ticket</h1>
<form class="form-panel" method="post" action="/tickets/new">
  <label>Summary title <input type="text" name="title" required placeholder="Short issue summary"></label>
  <label>ServiceNow INC <input type="text" name="servicenow_inc" placeholder="INC0012345"></label>
  <label>ServiceNow sys_id <input type="text" name="servicenow_sys_id"></label>
  <button class="btn btn-primary" type="submit">Create ticket</button>
</form>"""
    return HttpResponse.html(_desk_html(cfg, "New ticket", content, SidebarFocus(section="support")))


def _ticket_create(cfg: DeskConfig, fields: dict[str, str]) -> HttpResponse:
    title = (fields.get("title") or "").strip()
    if not title:
        return HttpResponse.html(page("Error", "<p>Title required.</p>", nav="support"), status=HTTPStatus.BAD_REQUEST)
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    try:
        ticket = tickets.create(
            title,
            servicenow_inc=_empty_none(fields.get("servicenow_inc")),
            servicenow_sys_id=_empty_none(fields.get("servicenow_sys_id")),
        )
    finally:
        tickets.close()
    return HttpResponse.redirect(_ticket_path(ticket))


def _ticket_detail(cfg: DeskConfig, slug: str, message: str | None) -> HttpResponse:
    ticket, archives, counts = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    sn_url = incident_url(cfg.servicenow_inc_url_template, ticket.servicenow_sys_id or "")
    sn_line = (
        f'<p class="meta"><a href="{html.escape(sn_url)}">ServiceNow</a></p>'
        if sn_url
        else ""
    )
    archive_lines = []
    for record in archives:
        n = counts.get(str(record.id), 0)
        archive_lines.append(
            f"<li>{html.escape(record.original_name)} "
            f"({record.byte_size} B, {html.escape(record.product_tag or '')}, parsed_lines={n})</li>"
        )
    product_opts = product_options_html(cfg.product_tags, blank_label="(generic parser)")
    asks = AskStore(cfg.db_path)
    try:
        chat_records = asks.list_for_ticket_chronological(ticket.id)
    finally:
        asks.close()
    chat_html = render_chat_thread(chat_records, {})

    content = f"""<h1>{html.escape(ticket.desk_ref or '')} — {html.escape(ticket.title)}</h1>
<p class="meta">Status: {ticket.status.value} · id: <span class="mono">{html.escape(ticket.id)}</span></p>
{sn_line}
<h2>Uploaded evidence</h2>
<ul>{''.join(archive_lines) if archive_lines else '<li>None yet</li>'}</ul>
<h2>Attach log</h2>
<form class="form-panel" method="post" action="/tickets/{html.escape(slug)}/attach" enctype="multipart/form-data">
  <label>Log file <input type="file" name="file" required></label>
  <label>Product
    <select name="product_tag">
      {product_opts}
    </select>
  </label>
  <button class="btn btn-primary" type="submit">Upload &amp; index</button>
</form>
{chat_html}
<h2>Ask</h2>
<form class="form-panel" method="post" action="/tickets/{html.escape(slug)}/ask">
  <label>Question <textarea name="question" required placeholder="What failed and when?"></textarea></label>
  <button class="btn btn-primary" type="submit">Run analysis</button>
</form>
<p class="toolbar"><a class="btn btn-secondary" href="/tickets/{html.escape(slug)}/work-note">Copy work note</a></p>"""
    return HttpResponse.html(
        _desk_html(
            cfg,
            ticket.desk_ref or "Ticket",
            content,
            SidebarFocus(section="support"),
            message=message,
        )
    )


def _ticket_attach(
    cfg: DeskConfig,
    slug: str,
    fields: dict[str, str],
    files: dict[str, tuple[str, bytes]],
) -> HttpResponse:
    ticket, _, _ = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    upload = first_file(files, "file")
    if upload is None:
        return HttpResponse.redirect(f"/tickets/{slug}?msg=" + urllib.parse.quote("No file uploaded"))
    filename, data = upload
    product_tag = _empty_none(fields.get("product_tag"))
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    archives = ArchiveStore(cfg.db_path, cfg.archives_dir)
    log_index = LogEventStore(cfg.db_path)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(filename).name
            path.write_bytes(data)
            record = archives.register_file(
                ticket.id,
                path,
                product_tag=product_tag,
            )
            summary = log_index.index_archive(record, product_tags=cfg.product_tags)
        msg = f"Attached {filename}"
        if summary.event_count:
            msg += f" ({summary.event_count} lines indexed)"
    finally:
        log_index.close()
        archives.close()
        tickets.close()
    return HttpResponse.redirect("/tickets/" + slug + "?msg=" + urllib.parse.quote(msg))


def _ticket_ask(cfg: DeskConfig, slug: str, fields: dict[str, str]) -> HttpResponse:
    question = (fields.get("question") or "").strip()
    if not question:
        return HttpResponse.redirect(f"/tickets/{slug}?msg=" + urllib.parse.quote("Question required"))
    ticket, _, _ = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    archives = ArchiveStore(cfg.db_path, cfg.archives_dir)
    manuals = ManualStore(cfg.db_path, cfg.manuals_dir)
    asks = AskStore(cfg.db_path)
    try:
        answer, chunks = ask_ticket(
            cfg,
            ticket.id,
            question,
            manual_store=manuals,
            archive_store=archives,
        )
        asks.save(ticket.id, answer)
    except AskError as exc:
        return HttpResponse.redirect(f"/tickets/{slug}?msg=" + urllib.parse.quote(str(exc)))
    finally:
        asks.close()
        manuals.close()
        archives.close()
        tickets.close()
    return HttpResponse.redirect(f"/tickets/{slug}#chat")


def _ticket_work_note(cfg: DeskConfig, slug: str) -> HttpResponse:
    ticket, _, _ = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    store = AskStore(cfg.db_path)
    try:
        records = store.list_for_ticket(ticket.id)
        if not records:
            body = "<p>No saved asks yet.</p>"
            return HttpResponse.html(page("Work note", body, nav="support"))
        note = format_work_note(ticket, records[0].answer, cfg)
    finally:
        store.close()
    content = f"""<h1>ServiceNow work note</h1>
<textarea readonly rows="18" style="width:100%">{html.escape(note)}</textarea>
<p class="toolbar"><a class="btn btn-secondary" href="/tickets/{html.escape(slug)}">Back to ticket</a></p>"""
    return HttpResponse.html(page("Work note", content, nav="support"))


def _admin_home(cfg: DeskConfig, message: str | None = None) -> HttpResponse:
    content = f"""<h1>Administration</h1>
<p class="toolbar"><a class="btn btn-secondary" href="/admin/doctor">Environment doctor</a></p>
<h2>Import manual (PDF)</h2>
<p class="meta">Display name is taken from the PDF metadata or original file name.</p>
<form class="form-panel" method="post" action="/admin/manual/import" enctype="multipart/form-data">
  <label>PDF files <input type="file" name="pdf" accept=".pdf" multiple required></label>
  <p class="meta">Select one or many PDFs; each title comes from the file or PDF metadata.</p>
  <label>Product
    <select name="product_tag" required>
      {product_options_html(cfg.product_tags, blank_label=None)}
    </select>
  </label>
  <button class="btn btn-primary" type="submit">Import into library</button>
</form>
<h2>Product list</h2>
<p class="meta">Current: {html.escape(", ".join(cfg.product_tags))}</p>
<form class="form-panel" method="post" action="/admin/products/add">
  <label>New product tag <input type="text" name="product_tag" required placeholder="e.g. xstudio"></label>
  <button class="btn btn-primary" type="submit">Add product</button>
</form>
<p class="meta">data_root={html.escape(str(cfg.data_root))} · ollama_model={html.escape(cfg.ollama_model)}</p>"""
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    try:
        rows = tickets.list_all()
    finally:
        tickets.close()
    actions = []
    for ticket in rows[:15]:
        slug = _slug(ticket)
        actions.append(
            f"<li>{html.escape(ticket.desk_ref or '')} "
            f'<form style="display:inline" method="post" action="/admin/tickets/{html.escape(slug)}/reindex">'
            f'<button class="btn btn-secondary" type="submit">Reindex</button></form> '
            f'<form style="display:inline" method="post" action="/admin/tickets/{html.escape(slug)}/share">'
            f'<button class="btn btn-secondary" type="submit">Vendor link</button></form></li>'
        )
    content += f"<h2>Tickets</h2><ul>{''.join(actions)}</ul>"
    return HttpResponse.html(page("Admin", content, nav="admin", message=message))


def _admin_doctor(cfg: DeskConfig) -> HttpResponse:
    report = format_report(run_checks(cfg))
    content = f"<h1>Doctor</h1><pre>{html.escape(report)}</pre>"
    return HttpResponse.html(page("Doctor", content, nav="admin"))


def _admin_add_product(cfg: DeskConfig, fields: dict[str, str]) -> HttpResponse:
    raw = fields.get("product_tag") or ""
    config_file = cfg.config_file
    if config_file is None:
        return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote("No config file path"))
    try:
        add_product_tag(config_file, raw)
        msg = f"Added product {raw.strip()}"
    except ValueError as exc:
        msg = str(exc)
    return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote(msg))


def _admin_manual_import(
    cfg: DeskConfig,
    fields: dict[str, str],
    files: dict[str, tuple[str, bytes]],
) -> HttpResponse:
    uploads = file_parts(files, "pdf")
    product_tag = _empty_none(fields.get("product_tag"))
    if not uploads:
        return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote("No PDF selected"))
    if not product_tag:
        return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote("Product required"))
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        report = import_uploaded_bytes(store, uploads, product_tag=product_tag)
        for row in report.rows:
            if row.ok and row.manual_id:
                try_index_manual(cfg, store, row.manual_id)
        msg = format_bulk_summary(report)
    finally:
        store.close()
    return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote(msg))


def _admin_share(cfg: DeskConfig, slug: str, headers: dict[str, str]) -> HttpResponse:
    ticket, _, _ = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    try:
        token = tickets.ensure_vendor_token(ticket.id)
    finally:
        tickets.close()
    host = headers.get("Host", "127.0.0.1:8780")
    url = f"http://{host}/vendor/v/{token}/"
    content = f"""<h1>Vendor link</h1>
<p class="mono">{html.escape(url)}</p>
<p class="meta">Run <code>python3 -m fault_desk serve --port VENDOR_PORT</code> for vendor-only server, or use same host with serve vendor routes in a later block.</p>
<p><a href="/admin">Back</a></p>"""
    return HttpResponse.html(page("Share", content, nav="admin"))


def _admin_reindex(cfg: DeskConfig, slug: str) -> HttpResponse:
    ticket, archives, _ = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    log_index = LogEventStore(cfg.db_path)
    try:
        total = 0
        for record in archives:
            total += log_index.index_archive(
                record,
                product_tags=cfg.product_tags,
            ).event_count
    finally:
        log_index.close()
    return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote(f"Reindexed {total} events"))


def _admin_login_form(cfg: DeskConfig) -> HttpResponse:
    hint = "Admin key required." if cfg.admin_secret else ""
    content = f"""<h1>Admin sign-in</h1>
<p class="meta">{html.escape(hint or "Enter your local admin key.")}</p>
<form class="form-panel" method="post" action="/admin/login">
  <label>Admin key <input type="password" name="key" autocomplete="off"></label>
  <button class="btn btn-primary" type="submit">Continue</button>
</form>"""
    return HttpResponse.html(page("Admin", content, nav="admin"))


def _admin_login(cfg: DeskConfig, fields: dict[str, str]) -> HttpResponse:
    key = (fields.get("key") or "").strip()
    if cfg.admin_secret and key != cfg.admin_secret:
        return HttpResponse.html(_admin_denied(), status=HTTPStatus.FORBIDDEN)
    token = key or "local"
    cookie = f"fd_admin={token}; Path=/; HttpOnly; SameSite=Strict"
    return HttpResponse(
        status=HTTPStatus.SEE_OTHER,
        headers=[("Location", "/admin"), ("Set-Cookie", cookie), ("Content-Length", "0")],
        body=b"",
    )


def _admin_authorized(cfg: DeskConfig, headers: dict[str, str]) -> bool:
    if not cfg.admin_secret:
        return True
    cookies = _parse_cookies(headers.get("Cookie", ""))
    return cookies.get("fd_admin") == cfg.admin_secret


def _load_ticket(cfg: DeskConfig, slug: str):
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    archives = ArchiveStore(cfg.db_path, cfg.archives_dir)
    log_index = LogEventStore(cfg.db_path)
    try:
        tid = resolve_ticket_id(tickets, slug)
        if tid is None:
            return None, [], {}
        ticket = tickets.get(tid)
        if ticket is None:
            return None, [], {}
        attached = archives.list_for_ticket(tid)
        counts = {str(r.id): log_index.event_count(str(r.id)) for r in attached}
        return ticket, attached, counts
    finally:
        log_index.close()
        archives.close()
        tickets.close()


def _ticket_path(ticket: Ticket) -> str:
    return "/tickets/" + _slug(ticket)


def _slug(ticket: Ticket) -> str:
    return ticket.desk_ref or str(ticket.id)


def _form_body(headers: dict[str, str], body: bytes):
    ctype = headers.get("Content-Type", "")
    if ctype.startswith("multipart/form-data"):
        return parse_multipart(body, ctype)
    fields = urllib.parse.parse_qs(body.decode("utf-8", errors="replace"))
    return {k: v[0] if v else "" for k, v in fields.items()}, {}


def _first(params: dict[str, list[str]], key: str) -> str | None:
    values = params.get(key)
    if not values:
        return None
    return values[0]


def _empty_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _parse_cookies(header: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for part in header.split(";"):
        part = part.strip()
        if "=" in part:
            key, value = part.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def _not_found() -> str:
    return page("Not found", "<p>Not found.</p>", nav="support")


def _method_not_allowed() -> str:
    return page("Method not allowed", "<p>Method not allowed.</p>", nav="support")


def _admin_denied() -> str:
    return page("Admin", "<p>Admin access denied.</p>", nav="admin")