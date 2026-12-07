"""Uploaded log/manual bundle metadata (raw bytes stay on disk)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from fault_desk.tickets.models import ArchiveId, TicketId


@dataclass(frozen=True)
class ArchiveRecord:
    id: ArchiveId
    ticket_id: TicketId
    storage_path: Path
    original_name: str
    sha256: str
    byte_size: int
    uploaded_at: datetime
    product_tag: str | None = None