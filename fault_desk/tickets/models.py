"""Engineering ticket — ServiceNow link is text until API integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import NewType

TicketId = NewType("TicketId", str)
ArchiveId = NewType("ArchiveId", str)


class TicketStatus(str, Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    WAITING_VENDOR = "waiting_vendor"
    CLOSED = "closed"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Ticket:
    id: TicketId
    title: str
    status: TicketStatus
    created_at: datetime
    desk_ref: str | None = None
    servicenow_inc: str | None = None
    servicenow_sys_id: str | None = None
    owner: str | None = None
    vendor_token: str | None = None