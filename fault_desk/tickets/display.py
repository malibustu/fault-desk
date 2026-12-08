"""Plain-text ticket output for the CLI."""

from __future__ import annotations

from fault_desk.archives.models import ArchiveRecord
from fault_desk.config import DeskConfig
from fault_desk.servicenow import incident_url
from fault_desk.tickets.models import Ticket


def format_ticket_list_row(ticket: Ticket) -> str:
    created = ticket.created_at.strftime("%Y-%m-%d %H:%M UTC")
    inc = ticket.servicenow_inc or ""
    ref = ticket.desk_ref or ""
    return f"{ref}\t{ticket.id}\t{ticket.status.value}\t{created}\t{inc}\t{ticket.title}"


def format_ticket_show(
    ticket: Ticket,
    archives: list[ArchiveRecord],
    cfg: DeskConfig,
    *,
    parsed_event_counts: dict[str, int] | None = None,
) -> str:
    lines = [
        f"desk_ref: {ticket.desk_ref or '(pending)'}",
        f"id: {ticket.id}",
        f"title: {ticket.title}",
        f"status: {ticket.status.value}",
        f"created: {ticket.created_at.isoformat()}",
    ]
    if ticket.owner:
        lines.append(f"owner: {ticket.owner}")
    if ticket.servicenow_inc:
        lines.append(f"servicenow_inc: {ticket.servicenow_inc}")
    if ticket.servicenow_sys_id:
        lines.append(f"servicenow_sys_id: {ticket.servicenow_sys_id}")
    url = incident_url(cfg.servicenow_inc_url_template, ticket.servicenow_sys_id)
    if url:
        lines.append(f"servicenow_url: {url}")
    elif ticket.servicenow_inc and cfg.servicenow_inc_url_template:
        lines.append("servicenow_url: (add --sys-id on create for a deep link)")
    lines.append(f"archives: {len(archives)}")
    for record in archives:
        tag = record.product_tag or ""
        parsed = ""
        if parsed_event_counts is not None:
            n = parsed_event_counts.get(str(record.id), 0)
            parsed = f"\tparsed_lines={n}"
        lines.append(
            f"  - {record.id}\t{record.original_name}\t{tag}\t{record.byte_size} B"
            f"{parsed}\tsha256={record.sha256[:16]}…"
        )
    return "\n".join(lines)