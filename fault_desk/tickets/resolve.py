"""Resolve CLI ticket argument: hex id or desk reference."""

from __future__ import annotations

from fault_desk.tickets.desk_ref import normalize_desk_ref
from fault_desk.tickets.models import TicketId
from fault_desk.tickets.store import TicketStore


def resolve_ticket_id(store: TicketStore, user_input: str) -> TicketId | None:
    raw = user_input.strip()
    if store.get(TicketId(raw)) is not None:
        return TicketId(raw)
    normalized = normalize_desk_ref(raw)
    ticket = store.get_by_desk_ref(normalized)
    if ticket is not None:
        return ticket.id
    ticket = store.get_by_desk_ref(raw.upper())
    if ticket is not None:
        return ticket.id
    return None