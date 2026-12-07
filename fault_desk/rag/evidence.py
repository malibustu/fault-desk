"""Retrieved excerpts with stable citation ids."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

SourceKind = Literal["manual", "log"]


@dataclass(frozen=True)
class EvidenceChunk:
    evidence_id: str
    source: SourceKind
    label: str
    excerpt: str


def manual_evidence_id(manual_id: str, page_number: int) -> str:
    return f"manual:{manual_id}:p{page_number}"


def log_evidence_id(archive_id: str, line_number: int) -> str:
    return f"log:{archive_id}:L{line_number}"