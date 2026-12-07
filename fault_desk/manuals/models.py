"""Manual library metadata and search hits."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ManualId = str


@dataclass(frozen=True)
class ManualDocument:
    id: ManualId
    title: str
    product_tag: str | None
    storage_path: Path
    sha256: str
    page_count: int
    imported_at: datetime


@dataclass(frozen=True)
class ManualSearchHit:
    manual_id: ManualId
    title: str
    product_tag: str | None
    page_number: int
    snippet: str