"""Log parser plugin interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from fault_desk.parsers.models import ParsedLogEvent


class LogParser(ABC):
    name: str
    product_tags: frozenset[str]

    @abstractmethod
    def parse_text_file(self, path: Path) -> list[ParsedLogEvent]:
        """Return one row per indexable log line (synthetic fixtures only in tests)."""