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
from fault_desk.rag.ask import AskError, ask_ticket, format_answer_human
from fault_desk.servicenow import incident_url
from fault_desk.servicenow_work_note import format_work_note
from fault_desk.tickets.models import Ticket
from fault_desk.tickets.resolve import resolve_ticket_id
from fault_desk.tickets.store import TicketStore
from fault_desk.web.layout import page
from fault_desk.web.multipart import parse_multipart

_PRODUCT_TAGS = ("xt_via", "live_production", "xsquare", "ipdirector", "evs", "map")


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

    if parts == ["manuals"]:
        if method == "GET":
            return _manuals_search(cfg, _first(params, "q"))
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
        "<table><thead><tr><th>Desk ref</th><th>Title</th><th>INC</th><th>Status</th></tr></thead>"
        f"<tbody>{''.join(body_rows) if body_rows else '<tr><td colspan=4>No tickets</td></tr>'}</tbody></table>"
    )
    content = f"""<h1>Tickets</h1>
<p><a href="/tickets/new">New ticket</a></p>
{table}"""
    return HttpResponse.html(page("Tickets", content, nav="support", message=message))


def _ticket_new_form() -> HttpResponse:
    content = """<h1>New ticket</h1>
<form method="post" action="/tickets/new">
  <label>Title <input type="text" name="title" required></label>
  <label>ServiceNow INC <input type="text" name="servicenow_inc"></label>
  <label>ServiceNow sys_id <input type="text" name="servicenow_sys_id"></label>
  <button type="submit">Create</button>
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
    product_opts = "".join(
        f'<option value="{html.escape(tag)}">{html.escape(tag)}</option>' for tag in _PRODUCT_TAGS
    )
    ask_block = ""
    flash = message
    if message and message.startswith("ask:"):
        ask_block = f'<div class="card"><h2>Last ask</h2><pre>{html.escape(message[4:])}</pre></div>'
        flash = None

    content = f"""<h1>{html.escape(ticket.desk_ref or '')} — {html.escape(ticket.title)}</h1>
<p class="meta">Status: {ticket.status.value} · id: <span class="mono">{html.escape(ticket.id)}</span></p>
{sn_line}
<h2>Uploaded evidence</h2>
<ul>{''.join(archive_lines) if archive_lines else '<li>None yet</li>'}</ul>
<h2>Attach log</h2>
<form method="post" action="/tickets/{html.escape(slug)}/attach" enctype="multipart/form-data">
  <label>File <input type="file" name="file" required></label>
  <label>Product
    <select name="product_tag">
      <option value="">(generic parser)</option>
      {product_opts}
    </select>
  </label>
  <button type="submit">Upload</button>
</form>
<h2>Ask (Ollama)</h2>
<form method="post" action="/tickets/{html.escape(slug)}/ask">
  <label>Question <textarea name="question" required></textarea></label>
  <button type="submit">Ask</button>
</form>
<p><a href="/tickets/{html.escape(slug)}/work-note">Latest work note (copy)</a></p>
{ask_block}"""
    return HttpResponse.html(page(ticket.desk_ref or "Ticket", content, nav="support", message=flash))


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
            summary = log_index.index_archive(record)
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
    text = format_answer_human(answer, chunks)
    encoded = urllib.parse.quote("ask:" + text)
    if len(encoded) > 1500:
        return _ticket_detail(cfg, slug, f"Ask saved. View work note or run CLI for full text.")
    return HttpResponse.redirect(f"/tickets/{slug}?msg={encoded}")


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
<textarea readonly rows="18" style="width:100%;max-width:40rem">{html.escape(note)}</textarea>
<p><a href="/tickets/{html.escape(slug)}">Back to ticket</a></p>"""
    return HttpResponse.html(page("Work note", content, nav="support"))


def _manuals_search(cfg: DeskConfig, query: str | None) -> HttpResponse:
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        hits = store.search(query, limit=25) if query else []
        docs = store.list_documents()
    finally:
        store.close()
    rows = []
    for hit in hits:
        rows.append(
            f"<li><strong>{html.escape(hit.title)}</strong> p.{hit.page_number} "
            f"— {html.escape(hit.snippet[:200])}</li>"
        )
    lib = ", ".join(html.escape(d.title) for d in docs[:20])
    if len(docs) > 20:
        lib += f" … ({len(docs)} total)"
    content = f"""<h1>Manual library</h1>
<p class="meta">Imported: {lib or '(none)'}</p>
<form method="get" action="/manuals">
  <label>Search <input type="text" name="q" value="{html.escape(query or '')}"></label>
  <button type="submit">Search</button>
</form>
<ul>{''.join(rows) if rows else '<li>No hits</li>' if query else '<li>Enter a query</li>'}</ul>"""
    return HttpResponse.html(page("Manuals", content, nav="manuals"))


def _admin_home(cfg: DeskConfig, message: str | None = None) -> HttpResponse:
    content = f"""<h1>Admin</h1>
<ul>
  <li><a href="/admin/doctor">Doctor / environment</a></li>
</ul>
<h2>Import manual (PDF)</h2>
<form method="post" action="/admin/manual/import" enctype="multipart/form-data">
  <label>PDF <input type="file" name="pdf" accept=".pdf" required></label>
  <label>Title <input type="text" name="title"></label>
  <label>Product
    <select name="product_tag">
      <option value=""></option>
      {"".join(f'<option value="{t}">{t}</option>' for t in _PRODUCT_TAGS)}
    </select>
  </label>
  <button type="submit">Import</button>
</form>
<p class="meta">Config: data_root={html.escape(str(cfg.data_root))}, model={html.escape(cfg.ollama_model)}</p>"""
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
            f'<button type="submit">Reindex logs</button></form> '
            f'<form style="display:inline" method="post" action="/admin/tickets/{html.escape(slug)}/share">'
            f'<button type="submit">Vendor share link</button></form></li>'
        )
    content += f"<h2>Tickets</h2><ul>{''.join(actions)}</ul>"
    return HttpResponse.html(page("Admin", content, nav="admin", message=message))


def _admin_doctor(cfg: DeskConfig) -> HttpResponse:
    report = format_report(run_checks(cfg))
    content = f"<h1>Doctor</h1><pre>{html.escape(report)}</pre>"
    return HttpResponse.html(page("Doctor", content, nav="admin"))


def _admin_manual_import(
    cfg: DeskConfig,
    fields: dict[str, str],
    files: dict[str, tuple[str, bytes]],
) -> HttpResponse:
    upload = files.get("pdf")
    if upload is None:
        return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote("No PDF"))
    filename, data = upload
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(filename).name
            path.write_bytes(data)
            doc = store.import_pdf(
                path,
                title=_empty_none(fields.get("title")),
                product_tag=_empty_none(fields.get("product_tag")),
            )
        msg = f"Imported {doc.title} ({doc.page_count} pages)"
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
            total += log_index.index_archive(record).event_count
    finally:
        log_index.close()
    return HttpResponse.redirect("/admin?msg=" + urllib.parse.quote(f"Reindexed {total} events"))


def _admin_login_form(cfg: DeskConfig) -> HttpResponse:
    hint = "Admin key required." if cfg.admin_secret else ""
    content = f"""<h1>Admin login</h1>
<p class="meta">{html.escape(hint)}</p>
<form method="post" action="/admin/login">
  <label>Key <input type="text" name="key" autocomplete="off"></label>
  <button type="submit">Continue</button>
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