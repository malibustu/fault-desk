"""Serve packaged static assets (fonts, etc.) for the desk UI."""

from __future__ import annotations

import mimetypes
from http import HTTPStatus
from pathlib import Path

from fault_desk.web.http_response import HttpResponse

_STATIC_ROOT = Path(__file__).resolve().parent / "static"


def try_static_response(path: str) -> HttpResponse | None:
    if not path.startswith("/static/"):
        return None
    relative = path.removeprefix("/static/").lstrip("/")
    if not relative or ".." in relative.split("/"):
        return HttpResponse.html("Not found", status=HTTPStatus.NOT_FOUND)
    file_path = (_STATIC_ROOT / relative).resolve()
    try:
        file_path.relative_to(_STATIC_ROOT.resolve())
    except ValueError:
        return HttpResponse.html("Not found", status=HTTPStatus.NOT_FOUND)
    if not file_path.is_file():
        return HttpResponse.html("Not found", status=HTTPStatus.NOT_FOUND)
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    return HttpResponse(
        body=file_path.read_bytes(),
        status=HTTPStatus.OK,
        headers=[("Content-Type", content_type), ("Cache-Control", "public, max-age=86400")],
    )