"""Choose a log parser from product tag and file type."""

from __future__ import annotations

from pathlib import Path

from fault_desk.parsers.base import LogParser
from fault_desk.parsers.evs_map import EvsMapLogParser
from fault_desk.parsers.generic import GenericLogParser
from fault_desk.parsers.models import ParsedLogEvent, ParseSummary

_TEXT_SUFFIXES = {".log", ".txt", ".out", ".csv", ".text", ""}

_GENERIC = GenericLogParser()
_EVS_MAP = EvsMapLogParser()
_ALL = (_EVS_MAP, _GENERIC)


def list_parsers() -> list[str]:
    return [parser.name for parser in _ALL]


def parse_archive_file(
    path: Path,
    *,
    product_tag: str | None,
    product_tags: tuple[str, ...] | None = None,
) -> tuple[list[ParsedLogEvent], ParseSummary]:
    if path.suffix.lower() not in _TEXT_SUFFIXES:
        return [], ParseSummary(parser_name="skip", event_count=0)
    parser = _select_parser(product_tag, product_tags)
    events = parser.parse_text_file(path)
    return events, ParseSummary(parser_name=parser.name, event_count=len(events))


def _select_parser(
    product_tag: str | None,
    product_tags: tuple[str, ...] | None,
) -> LogParser:
    if product_tag:
        tag = product_tag.lower().replace("-", "_")
        configured = product_tags or ()
        if tag in configured:
            return _EVS_MAP
        for parser in _ALL:
            if tag in parser.product_tags:
                return parser
    return _GENERIC