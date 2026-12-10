"""Threading HTTP server for the engineering desk UI."""

from __future__ import annotations

import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from pathlib import Path

from fault_desk.config import DeskConfig, default_config_path, load_config
from fault_desk.web.http_response import HttpResponse
from fault_desk.web.layout import UI_THEME_LABEL
from fault_desk.web.router import dispatch


def serve_desk(
    cfg: DeskConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8780,
    config_path: Path | None = None,
) -> None:
    cfg_path = config_path or cfg.config_file or default_config_path()
    handler = _handler_factory(cfg_path)
    server = ThreadingHTTPServer((host, port), handler)
    from pathlib import Path

    layout_path = Path(__file__).resolve().parent / "layout.py"
    print(
        f"fault_desk web UI http://{host}:{port}/  "
        f"theme={UI_THEME_LABEL}  (Ctrl+C to stop)"
    )
    print(f"  loading layout from {layout_path}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


def _handler_factory(cfg_path: Path):
    class DeskHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def do_GET(self) -> None:  # noqa: N802
            self._handle("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._handle("POST")

        def _handle(self, method: str) -> None:
            parsed = urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else b""
            header_map = {k: v for k, v in self.headers.items()}
            cfg = load_config(cfg_path)
            try:
                response = dispatch(
                    cfg,
                    method,
                    parsed.path,
                    parsed.query,
                    header_map,
                    body,
                )
            except Exception:
                traceback.print_exc()
                response = HttpResponse.html(
                    "<h1>Desk error</h1><p class=\"meta\">The request failed. "
                    "Check the terminal where <code>make run</code> is running for details.</p>",
                    status=HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            try:
                self.send_response(response.status.value)
                for key, value in response.headers:
                    self.send_header(key, value)
                self.end_headers()
                if response.body:
                    self.wfile.write(response.body)
            except (BrokenPipeError, ConnectionResetError):
                # Browser navigated away or cancelled during a slow POST (e.g. library Ask).
                return

    return DeskHandler