"""HTTP routes for engineering desk + admin UI."""

from __future__ import annotations

import html
import tempfile
import urllib.parse
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.asks.store import AskStore
from fault_desk.config import DeskConfig
from fault_desk.doctor import format_report, run_checks
from fault_desk.manuals.extract import ManualExtractError
from fault_desk.manuals.store import ManualStore
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.rag.ask import AskError, ask_ticket
from fault_desk.servicenow import incident_url
from fault_desk.servicenow_work_note import format_work_note
from fault_desk.tickets.models import Ticket
from fault_desk.tickets.resolve import resolve_ticket_id
from fault_desk.products import add_product_tag, product_options_html
from fault_desk.tickets.store import TicketStore
from fault_desk.web.layout import page
from fault_desk.web.multipart import parse_multipart
from fault_desk.web.render import render_chat_thread


@dataclass(frozen=True)
class HttpResponse:
    status: HTTPStatus
    headers: list[tuple[str, str]]
    body: bytes

    @staticmethod
    def html(content: str, *, status: HTTPStatus = HTTPStatus.OK) -> HttpResponse:
        data = content.encode("utf-8")
        return HttpResponse(
            status=status,
            headers=[("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data)))],
            body=data,
        )

    @staticmethod
    def redirect(location: str) -> HttpResponse:
        return HttpResponse(
            status=HTTPStatus.SEE_OTHER,
            headers=[("Location", location), ("Content-Length", "0")],
            body=b"",
        )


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

    if path == "/" or path == "":
        if method != "GET":
            return HttpResponse.html(_method_not_allowed(), status=HTTPStatus.METHOD_NOT_ALLOWED)
        return _ticket_list(cfg, message)

    if parts == ["tickets", "new"]:
        if method == "GET":
            return _ticket_new_form()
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
        if len(parts) == 1 and method == "GET":
            return _manuals_browse(
                cfg,
                query=_first(params, "q"),
                product=_first(params, "product"),
            )
        if len(parts) == 3 and parts[1] == "read" and method == "GET":
            page_no = int(_first(params, "page") or "1")
            return _manual_read(cfg, parts[2], page_no)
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


def _ticket_list(cfg: DeskConfig, message: str | None) -> HttpResponse:
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    try:
        rows = tickets.list_all()
    finally:
        tickets.close()
    body_rows = []
    for ticket in rows:
        ref = html.escape(ticket.desk_ref or "")
        link = html.escape(_ticket_path(ticket))
        title = html.escape(ticket.title)
        inc = html.escape(ticket.servicenow_inc or "")
        body_rows.append(
            f'<tr><td><a href="{link}">{ref}</a></td>'
            f"<td>{title}</td><td>{inc}</td><td>{ticket.status.value}</td></tr>"
        )
    table = (
        '<table class="data"><thead><tr><th>Desk ref</th><th>Title</th><th>INC</th><th>Status</th></tr></thead>'
        f'<tbody>{"".join(body_rows) if body_rows else "<tr><td colspan=4>No tickets yet</td></tr>"}</tbody></table>'
    )
    content = f"""<h1>Tickets</h1>
<p class="meta">Engineering investigations with evidence and local AI hypotheses.</p>
<div class="toolbar"><a class="btn btn-primary" href="/tickets/new">New ticket</a></div>
{table}"""
    return HttpResponse.html(page("Tickets", content, nav="support", message=message))


def _ticket_new_form() -> HttpResponse:
    content = """<h1>New ticket</h1>
<form class="form-panel" method="post" action="/tickets/new">
  <label>Summary title <input type="text" name="title" required placeholder="Short issue summary"></label>
  <label>ServiceNow INC <input type="text" name="servicenow_inc" placeholder="INC0012345"></label>
  <label>ServiceNow sys_id <input type="text" name="servicenow_sys_id"></label>
  <button class="btn btn-primary" type="submit">Create ticket</button>
</form>"""
    return HttpResponse.html(page("New ticket", content, nav="support"))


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
    return HttpResponse.html(page(ticket.desk_ref or "Ticket", content, nav="support", message=message))


def _ticket_attach(
    cfg: DeskConfig,
    slug: str,
    fields: dict[str, str],
    files: dict[str, tuple[str, bytes]],
) -> HttpResponse:
    ticket, _, _ = _load_ticket(cfg, slug)
    if ticket is None:
        return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
    upload = files.get("file")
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


def _manuals_browse(cfg: DeskConfig, *, query: str | None, product: str | None) -> HttpResponse:
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        docs = store.list_documents_sorted()
        if product:
            docs = [d for d in docs if (d.product_tag or "") == product]
        hits = (
            store.search(query, product_tag=product or None, limit=30)
            if query
            else []
        )
    finally:
        store.close()
    grouped: dict[str, list] = {}
    for doc in docs:
        key = doc.product_tag or "(uncategorised)"
        grouped.setdefault(key, []).append(doc)
    catalog_parts = []
    for product_name in sorted(grouped.keys(), key=lambda s: s.lower()):
        rows = grouped[product_name]
        lines = []
        for doc in rows:
            link = f"/manuals/read/{html.escape(doc.id)}?page=1"
            lines.append(
                f'<div class="manual-row"><a href="{link}">{html.escape(doc.title)}</a> '
                f'<span class="meta">({doc.page_count} pages)</span></div>'
            )
        catalog_parts.append(
            f'<div class="product-group"><h2>{html.escape(product_name)}</h2>{"".join(lines)}</div>'
        )
    hit_lines = []
    for hit in hits:
        link = f"/manuals/read/{html.escape(hit.manual_id)}?page={hit.page_number}"
        hit_lines.append(
            f'<li><a href="{link}"><strong>{html.escape(hit.title)}</strong></a> '
            f"p.{hit.page_number} — {html.escape(hit.snippet[:220])}</li>"
        )
    search_block = (
        f"<h2>Search results</h2><ul>{''.join(hit_lines)}</ul>"
        if query
        else ""
    )
    content = f"""<h1>Manual library</h1>
<p class="meta">Titles come from the PDF file name or embedded document title — not nicknames.</p>
<form class="form-panel" method="get" action="/manuals">
  <label>Search <input type="text" name="q" value="{html.escape(query or '')}" placeholder="Codec, ingest, error code…"></label>
  <label>Product filter
    <select name="product">
      {product_options_html(cfg.product_tags, blank_label="All products", selected=product or "")}
    </select>
  </label>
  <button class="btn btn-primary" type="submit">Search library</button>
</form>
{search_block}
<h2>By product</h2>
{''.join(catalog_parts) if catalog_parts else '<p class="meta">No manuals imported yet.</p>'}
"""
    return HttpResponse.html(page("Manuals", content, nav="manuals"))


def _manual_read(cfg: DeskConfig, manual_id: str, page_number: int) -> HttpResponse:
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        doc = store.get_document(manual_id)
        if doc is None:
            return HttpResponse.html(_not_found(), status=HTTPStatus.NOT_FOUND)
        pages = store.list_page_numbers(manual_id)
        if not pages:
            pages = list(range(1, doc.page_count + 1))
        if page_number not in pages:
            page_number = pages[0] if pages else 1
        body = store.page_excerpt(manual_id, page_number, max_chars=12000)
        idx = pages.index(page_number)
        prev_link = ""
        next_link = ""
        if idx > 0:
            p = pages[idx - 1]
            prev_link = f'<a href="/manuals/read/{html.escape(manual_id)}?page={p}">← Page {p}</a>'
        if idx < len(pages) - 1:
            n = pages[idx + 1]
            next_link = f'<a href="/manuals/read/{html.escape(manual_id)}?page={n}">Page {n} →</a>'
    finally:
        store.close()
    product = html.escape(doc.product_tag or "(none)")
    content = f"""<h1>{html.escape(doc.title)}</h1>
<p class="meta">Product: {product} · Page {page_number} of {doc.page_count}</p>
<div class="page-nav">{prev_link} {next_link}</div>
<div class="reader"><pre>{html.escape(body)}</pre></div>
<p class="toolbar"><a class="btn btn-secondary" href="/manuals">← Library</a></p>"""
    return HttpResponse.html(page(doc.title, content, nav="manuals"))


def _admin_home(cfg: DeskConfig, message: str | None = None) -> HttpResponse:
    content = f"""<h1>Administration</h1>
<p class="toolbar"><a class="btn btn-secondary" href="/admin/doctor">Environment doctor</a></p>
<h2>Import manual (PDF)</h2>
<p class="meta">Display name is taken from the PDF metadata or original file name.</p>
<form class="form-panel" method="post" action="/admin/manual/import" enctype="multipart/form-data">
  <label>PDF file <input type="file" name="pdf" accept=".pdf" required></label>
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
    upload = files.get("pdf")
    product_tag = _empty_none(fields.get("product_tag"))
    if upload is None:
        return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote("No PDF"))
    if not product_tag:
        return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote("Product required"))
    filename, data = upload
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(filename).name
            path.write_bytes(data)
            doc = store.import_pdf(path, product_tag=product_tag)
        msg = f'Imported "{doc.title}" ({doc.page_count} pages) under {product_tag}'
    except (FileNotFoundError, ManualExtractError) as exc:
        msg = str(exc)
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


def _form_body(headers: dict[str, str], body: bytes) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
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