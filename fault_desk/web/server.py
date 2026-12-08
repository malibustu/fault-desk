"""Threading HTTP server for the engineering desk UI."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from fault_desk.config import DeskConfig
from fault_desk.web.router import HttpResponse, dispatch


def serve_desk(
    cfg: DeskConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8780,
) -> None:
    handler = _handler_factory(cfg)
    server = ThreadingHTTPServer((host, port), handler)
    print(f"fault_desk web UI http://{host}:{port}/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


def _handler_factory(cfg: DeskConfig):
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
            response = dispatch(
                cfg,
                method,
                parsed.path,
                parsed.query,
                header_map,
                body,
            )
            self.send_response(response.status.value)
            for key, value in response.headers:
                self.send_header(key, value)
            self.end_headers()
            if response.body:
                self.wfile.write(response.body)

    return DeskHandler