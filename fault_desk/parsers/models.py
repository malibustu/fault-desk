"""Structured rows extracted from uploaded text logs."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedLogEvent:
    line_number: int
    severity: str | None
    stage: str | None
    job_id: str | None
    message: str
    excerpt: str


@dataclass(frozen=True)
class ParseSummary:
    parser_name: str
    event_count: int