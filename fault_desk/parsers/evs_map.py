"""EVS MAP family text logs — job id, stage, ingest/failure patterns."""

from __future__ import annotations

import re
from pathlib import Path

from fault_desk.parsers.base import LogParser
from fault_desk.parsers.generic import GenericLogParser
from fault_desk.parsers.models import ParsedLogEvent

_EVSTEMP = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}T[\d:.]+Z?)\s+job\s+(?P<job>\d+)\s+(?P<body>.+)$",
    re.I,
)
_FAILURE_STAGE = re.compile(r"\bfailure\s+on\s+(?P<stage>[\w.-]+)", re.I)
_ERROR_CODE = re.compile(r"\berror[_\s-]?code[=:\s]+(?P<code>[\w.-]+)", re.I)
_JOB_INLINE = re.compile(r"\bjob[=:\s]+(?P<job>\d+)\b", re.I)

_SUPPORTED_TAGS = frozenset(
    {
        "xt_via",
        "live_production",
        "xsquare",
        "ipdirector",
        "evs",
        "map",
    }
)


class EvsMapLogParser(LogParser):
    name = "evs_map"
    product_tags = _SUPPORTED_TAGS

    def __init__(self) -> None:
        self._generic = GenericLogParser()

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
            events.append(_enrich_line(index, stripped, lines))
        return events if events else self._generic.parse_text_file(path)


def _enrich_line(index: int, stripped: str, all_lines: list[str]) -> ParsedLogEvent:
    job_id: str | None = None
    stage: str | None = None
    severity: str | None = None
    message = stripped

    temp = _EVSTEMP.match(stripped)
    if temp:
        job_id = temp.group("job")
        body = temp.group("body")
        message = f"job {job_id} {body}"
        if re.search(r"\bfail", body, re.I):
            severity = "failure"
        fail = _FAILURE_STAGE.search(body)
        if fail:
            stage = fail.group("stage")
    else:
        job_m = _JOB_INLINE.search(stripped)
        if job_m:
            job_id = job_m.group("job")
        fail = _FAILURE_STAGE.search(stripped)
        if fail:
            stage = fail.group("stage")
            severity = severity or "failure"

    code_m = _ERROR_CODE.search(stripped)
    if code_m:
        message = f"{message} (code {code_m.group('code')})"

    if severity is None:
        if re.search(r"\b(ERROR|FATAL)\b", stripped):
            severity = "ERROR"
        elif re.search(r"\b(WARN|WARNING)\b", stripped):
            severity = "WARN"
        elif re.search(r"\bfail", stripped, re.I):
            severity = "failure"

    excerpt = _context_excerpt(all_lines, index)
    return ParsedLogEvent(
        line_number=index,
        severity=severity,
        stage=stage,
        job_id=job_id,
        message=message[:2000],
        excerpt=excerpt[:3000],
    )


def _context_excerpt(lines: list[str], line_number: int) -> str:
    start = max(0, line_number - 2)
    end = min(len(lines), line_number + 1)
    block = lines[start:end]
    return "\n".join(block).strip()