"""Gather manual + ticket-log excerpts for one question."""

from __future__ import annotations

import re
from pathlib import Path

from fault_desk.archives.models import ArchiveRecord
from fault_desk.archives.store import ArchiveStore
from fault_desk.manuals.store import ManualStore
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.rag.evidence import EvidenceChunk, log_evidence_id, manual_evidence_id
from fault_desk.tickets.models import TicketId

_TEXT_SUFFIXES = {".log", ".txt", ".out", ".csv", ".text", ""}
_MAX_READ_BYTES = 8_000_000
_MAX_LOG_HITS = 12
_MAX_MANUAL_HITS = 12


def retrieve_manuals(
    question: str,
    manual_store: ManualStore,
    *,
    product_tag: str | None = None,
) -> list[EvidenceChunk]:
    manual_hits = _search_manuals(question, manual_store, product_tag=product_tag)
    chunks: list[EvidenceChunk] = []
    for hit in manual_hits:
        eid = manual_evidence_id(hit.manual_id, hit.page_number)
        body = manual_store.page_excerpt(hit.manual_id, hit.page_number)
        excerpt = body or _strip_for_prompt(hit.snippet)
        chunks.append(
            EvidenceChunk(
                evidence_id=eid,
                source="manual",
                label=f"{hit.title} p.{hit.page_number}",
                excerpt=excerpt,
            )
        )
    return chunks


def retrieve_for_ticket(
    question: str,
    ticket_id: TicketId,
    *,
    manual_store: ManualStore,
    archive_store: ArchiveStore,
    log_event_store: LogEventStore | None = None,
) -> list[EvidenceChunk]:
    manual_hits = _search_manuals(question, manual_store, product_tag=None)
    chunks: list[EvidenceChunk] = []
    for hit in manual_hits:
        eid = manual_evidence_id(hit.manual_id, hit.page_number)
        body = manual_store.page_excerpt(hit.manual_id, hit.page_number)
        excerpt = body or _strip_for_prompt(hit.snippet)
        chunks.append(
            EvidenceChunk(
                evidence_id=eid,
                source="manual",
                label=f"{hit.title} p.{hit.page_number}",
                excerpt=excerpt,
            )
        )

    archives = archive_store.list_for_ticket(ticket_id)
    log_chunks = _search_archives(question, archives, log_event_store)
    chunks.extend(log_chunks[:_MAX_LOG_HITS])
    return chunks


def _search_manuals(
    question: str,
    manual_store: ManualStore,
    *,
    product_tag: str | None,
) -> list:
    from fault_desk.manuals.models import ManualSearchHit

    hits = manual_store.search(question, product_tag=product_tag, limit=_MAX_MANUAL_HITS)
    if hits:
        return hits
    seen: set[tuple[str, int]] = set()
    merged: list[ManualSearchHit] = []
    for token in _query_tokens(question)[:6]:
        for hit in manual_store.search(token, product_tag=product_tag, limit=4):
            key = (hit.manual_id, hit.page_number)
            if key in seen:
                continue
            seen.add(key)
            merged.append(hit)
            if len(merged) >= _MAX_MANUAL_HITS:
                return merged
    return merged


def _search_archives(
    question: str,
    archives: list[ArchiveRecord],
    log_event_store: LogEventStore | None,
) -> list[EvidenceChunk]:
    if log_event_store is not None:
        parsed_hits = log_event_store.search_archives(question, archives, limit=_MAX_LOG_HITS)
        if parsed_hits:
            return parsed_hits
    tokens = _query_tokens(question)
    if not tokens:
        return _fallback_log_context(archives)
    scored: list[tuple[int, EvidenceChunk]] = []
    for archive in archives:
        path = archive.storage_path
        if path.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > _MAX_READ_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        for index, line in enumerate(lines, start=1):
            lowered = line.lower()
            score = sum(1 for token in tokens if token in lowered)
            if score == 0:
                continue
            start = max(0, index - 2)
            end = min(len(lines), index + 1)
            excerpt = "\n".join(lines[start:end]).strip()
            eid = log_evidence_id(archive.id, index)
            label = f"{archive.original_name}:{index}"
            scored.append(
                (
                    score,
                    EvidenceChunk(
                        evidence_id=eid,
                        source="log",
                        label=label,
                        excerpt=excerpt,
                    ),
                )
            )
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return _fallback_log_context(archives)
    return [chunk for _, chunk in scored]


def _fallback_log_context(archives: list[ArchiveRecord]) -> list[EvidenceChunk]:
    """When no keyword hits, give the model a small slice of each text log."""
    chunks: list[EvidenceChunk] = []
    for archive in archives[:3]:
        path = archive.storage_path
        if path.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[:5]
        except OSError:
            continue
        for index, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            chunks.append(
                EvidenceChunk(
                    evidence_id=log_evidence_id(archive.id, index),
                    source="log",
                    label=f"{archive.original_name}:{index}",
                    excerpt=line.strip()[:500],
                )
            )
    return chunks[:8]


def _query_tokens(question: str) -> list[str]:
    raw = re.findall(r"[\w][\w.-]*", question.lower(), flags=re.UNICODE)
    # Drop very short noise unless numeric (job ids).
    tokens: list[str] = []
    for token in raw:
        if token.isdigit() or len(token) >= 3:
            tokens.append(token)
    return tokens


def _strip_for_prompt(text: str) -> str:
    cleaned = text.replace("[[", "").replace("]]", "")
    return cleaned.strip()[:2000]