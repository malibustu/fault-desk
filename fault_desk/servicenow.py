"""Build ServiceNow links from config template — no API in Block 1."""

from __future__ import annotations


def incident_url(template: str | None, sys_id: str | None) -> str | None:
    if not template or not sys_id or not sys_id.strip():
        return None
    return template.format(sys_id=sys_id.strip())