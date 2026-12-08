"""Line-by-line parser — fallback for any text log."""

from __future__ import annotations

import re
from pathlib import Path

from fault_desk.parsers.base import LogParser
from fault_desk.parsers.models import ParsedLogEvent

_BRACKET_SEV = re.compile(r"\[(ERROR|WARN|WARNING|INFO|DEBUG)\]", re.I)
_SEV_WORD = re.compile(r"\b(error|fatal|failure|failed|warn)\b", re.I)


class GenericLogParser(LogParser):
    name = "generic"
    product_tags = frozenset()

    def parse_text_file(self, path: Path) -> list[ParsedLogEvent]:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
        lines = text.splitlines()
        events: list[ParsedLogEvent] = []
        for index, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            severity = _severity_from_line(stripped)
            events.append(
                ParsedLogEvent(
                    line_number=index,
                    severity=severity,
                    stage=None,
                    job_id=None,
                    message=stripped[:2000],
                    excerpt=stripped[:2000],
                )
            )
        return events


def _severity_from_line(line: str) -> str | None:
    match = _BRACKET_SEV.search(line)
    if match:
        return match.group(1).upper()
    word = _SEV_WORD.search(line)
    if word:
        return word.group(1).lower()
    return None