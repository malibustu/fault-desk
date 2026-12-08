"""Read-only HTTP view for one ticket (vendor token)."""

from __future__ import annotations

import html
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from fault_desk.archives.store import ArchiveStore
from fault_desk.config import DeskConfig
from fault_desk.servicenow import incident_url
from fault_desk.tickets.models import TicketId
from fault_desk.tickets.store import TicketStore


def serve_vendor(
    cfg: DeskConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> None:
    handler = _handler_factory(cfg)
    server = ThreadingHTTPServer((host, port), handler)
    print(f"fault_desk vendor view http://{host}:{port}/v/<token>/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


def _handler_factory(cfg: DeskConfig):
    class VendorHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/" or path == "":
                self._text(
                    HTTPStatus.OK,
                    "Vendor read-only view. Open /v/<vendor_token>/\n",
                )
                return
            parts = [p for p in path.split("/") if p]
            if len(parts) < 2 or parts[0] != "v":
                self._text(HTTPStatus.NOT_FOUND, "Not found\n")
                return
            token = parts[1]
            tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
            archives = ArchiveStore(cfg.db_path, cfg.archives_dir)
            try:
                ticket = tickets.get_by_vendor_token(token)
                if ticket is None:
                    self._text(HTTPStatus.NOT_FOUND, "Unknown or unset vendor link\n")
                    return
                tid = TicketId(ticket.id)
                if len(parts) == 2 or (len(parts) == 3 and parts[2] == ""):
                    self._html_ticket(cfg, ticket, archives.list_for_ticket(tid))
                    return
                if len(parts) == 4 and parts[2] == "file":
                    self._download(archives, tid, parts[3])
                    return
            finally:
                tickets.close()
                archives.close()
            self._text(HTTPStatus.NOT_FOUND, "Not found\n")

        def _html_ticket(self, cfg: DeskConfig, ticket, archive_rows) -> None:
            sn_url = incident_url(cfg.servicenow_inc_url_template, ticket.servicenow_sys_id or "")
            rows = []
            for record in archive_rows:
                href = f"/v/{ticket.vendor_token}/file/{record.id}"
                rows.append(
                    f"<li><a href=\"{html.escape(href)}\">"
                    f"{html.escape(record.original_name)}</a> "
                    f"({record.byte_size} B, {html.escape(record.product_tag or '')})</li>"
                )
            archive_html = "\n".join(rows) if rows else "<li>No uploads</li>"
            inc = html.escape(ticket.servicenow_inc or "")
            sn_link = (
                f'<p><a href="{html.escape(sn_url)}">ServiceNow incident</a></p>'
                if sn_url
                else ""
            )
            body = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{html.escape(ticket.title)}</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; max-width: 52rem; }}
h1 {{ font-size: 1.25rem; }}
.meta {{ color: #444; }}
</style></head><body>
<h1>{html.escape(ticket.title)}</h1>
<p class="meta">Desk ref: {html.escape(ticket.desk_ref or '')} · Status: {html.escape(ticket.status.value)} · INC: {inc}</p>
{sn_link}
<h2>Uploaded evidence</h2>
<ul>{archive_html}</ul>
<p class="meta">Read-only vendor view. No other tickets are visible.</p>
</body></html>"""
            self._html(HTTPStatus.OK, body)

        def _download(self, archives: ArchiveStore, ticket_id: TicketId, archive_id: str) -> None:
            for record in archives.list_for_ticket(ticket_id):
                if record.id != archive_id:
                    continue
                path = record.storage_path
                if not path.is_file():
                    self._text(HTTPStatus.NOT_FOUND, "File missing\n")
                    return
                data = path.read_bytes()
                mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(data)))
                self.send_header(
                    "Content-Disposition",
                    f'attachment; filename="{path.name}"',
                )
                self.end_headers()
                self.wfile.write(data)
                return
            self._text(HTTPStatus.NOT_FOUND, "Not found\n")

        def _text(self, status: HTTPStatus, body: str) -> None:
            encoded = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def _html(self, status: HTTPStatus, body: str) -> None:
            encoded = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    return VendorHandler