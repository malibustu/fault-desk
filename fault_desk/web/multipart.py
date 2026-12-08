"""Minimal multipart/form-data parser for file uploads."""

from __future__ import annotations


def parse_multipart(body: bytes, content_type: str) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
    """Return (fields, files) where files[name] is (filename, raw bytes)."""
    boundary = _boundary(content_type)
    if boundary is None:
        return {}, {}
    delimiter = b"--" + boundary
    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes]] = {}
    for part in body.split(delimiter):
        part = part.strip(b"\r\n")
        if not part or part == b"--":
            continue
        header_block, _, payload = part.partition(b"\r\n\r\n")
        if not payload:
            continue
        payload = payload.rstrip(b"\r\n")
        headers = _parse_headers(header_block.decode("utf-8", errors="replace"))
        disposition = headers.get("content-disposition", "")
        name = _param(disposition, "name")
        if not name:
            continue
        filename = _param(disposition, "filename")
        if filename:
            files[name] = (filename, payload)
        else:
            fields[name] = payload.decode("utf-8", errors="replace")
    return fields, files


def _boundary(content_type: str) -> bytes | None:
    for piece in content_type.split(";"):
        piece = piece.strip()
        if piece.startswith("boundary="):
            value = piece.split("=", 1)[1].strip().strip('"')
            return value.encode("utf-8")
    return None


def _parse_headers(block: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        result[key.strip().lower()] = value.strip()
    return result


def _param(header: str, key: str) -> str | None:
    for piece in header.split(";"):
        piece = piece.strip()
        if piece.startswith(f"{key}="):
            return piece.split("=", 1)[1].strip().strip('"')
    return None