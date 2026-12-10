"""HTTP response helper for the desk UI."""

from __future__ import annotations

from dataclasses import dataclass
from http import HTTPStatus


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
            headers=[
                ("Content-Type", "text/html; charset=utf-8"),
                ("Content-Length", str(len(data))),
                ("Cache-Control", "no-store, must-revalidate"),
            ],
            body=data,
        )

    @staticmethod
    def redirect(location: str) -> HttpResponse:
        return HttpResponse(
            status=HTTPStatus.SEE_OTHER,
            headers=[("Location", location), ("Content-Length", "0")],
            body=b"",
        )