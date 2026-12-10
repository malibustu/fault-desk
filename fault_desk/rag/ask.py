"""Ticket-scoped ask: retrieve → Ollama → validated hypotheses."""

from __future__ import annotations

import json
from typing import Any, Callable

from fault_desk.archives.store import ArchiveStore
from fault_desk.config import DeskConfig
from fault_desk.llm.ollama import OllamaError, chat_json
from fault_desk.manuals.store import ManualStore
from fault_desk.rag.evidence import EvidenceChunk
from fault_desk.rag.prompt import build_messages
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.rag.manual_retrieval import retrieve_manual_library
from fault_desk.rag.retrieve import retrieve_for_ticket
from fault_desk.rag.schema import AskAnswer, SchemaError, parse_ask_answer
from fault_desk.tickets.models import TicketId

ChatJsonFn = Callable[[str, str, list[dict[str, str]]], dict[str, Any]]


class AskError(Exception):
    """Ask pipeline failed."""


def ask_ticket(
    cfg: DeskConfig,
    ticket_id: TicketId,
    question: str,
    *,
    manual_store: ManualStore,
    archive_store: ArchiveStore,
    chat_fn: ChatJsonFn | None = None,
) -> tuple[AskAnswer, list[EvidenceChunk]]:
    log_events = LogEventStore(cfg.db_path)
    try:
        chunks = retrieve_for_ticket(
            question,
            ticket_id,
            manual_store=manual_store,
            archive_store=archive_store,
            log_event_store=log_events,
        )
    finally:
        log_events.close()
    allowed = frozenset(c.evidence_id for c in chunks)
    messages = build_messages(question, chunks)
    try:
        if chat_fn is not None:
            raw = chat_fn(cfg.ollama_host, cfg.ollama_model, messages)
        else:
            raw = chat_json(cfg.ollama_host, cfg.ollama_model, messages)
    except OllamaError as exc:
        raise AskError(str(exc)) from exc

    raw.setdefault("question", question.strip())
    try:
        answer = parse_ask_answer(raw, allowed_evidence=allowed)
    except SchemaError as exc:
        raise AskError(f"Invalid model JSON: {exc}") from exc
    return answer, chunks


def ask_manual_library(
    cfg: DeskConfig,
    question: str,
    *,
    manual_store: ManualStore,
    product_tag: str | None = None,
    chat_fn: ChatJsonFn | None = None,
) -> tuple[AskAnswer, list[EvidenceChunk]]:
    chunks = retrieve_manual_library(
        question,
        manual_store,
        cfg=cfg,
        product_tag=product_tag,
    )
    allowed = frozenset(c.evidence_id for c in chunks)
    messages = build_messages(question, chunks)
    try:
        if chat_fn is not None:
            raw = chat_fn(cfg.ollama_host, cfg.ollama_model, messages)
        else:
            raw = chat_json(cfg.ollama_host, cfg.ollama_model, messages)
    except OllamaError as exc:
        raise AskError(str(exc)) from exc
    raw.setdefault("question", question.strip())
    try:
        answer = parse_ask_answer(raw, allowed_evidence=allowed)
    except SchemaError as exc:
        raise AskError(f"Invalid model JSON: {exc}") from exc
    return answer, chunks


def format_answer_human(answer: AskAnswer, chunks: list[EvidenceChunk]) -> str:
    by_id = {c.evidence_id: c for c in chunks}
    lines = [f"question: {answer.question}", ""]
    for hyp in answer.hypotheses:
        lines.append(f"#{hyp.rank} ({hyp.confidence}) {hyp.summary}")
        for eid in hyp.supporting:
            label = by_id[eid].label if eid in by_id else eid
            lines.append(f"    + {eid} ({label})")
        for eid in hyp.contradicting:
            label = by_id[eid].label if eid in by_id else eid
            lines.append(f"    - {eid} ({label})")
        lines.append("")
    if answer.not_in_evidence:
        lines.append("not_in_evidence:")
        for gap in answer.not_in_evidence:
            lines.append(f"  - {gap}")
    return "\n".join(lines).rstrip()


def answer_to_json(answer: AskAnswer) -> str:
    payload = {
        "question": answer.question,
        "hypotheses": [
            {
                "rank": h.rank,
                "summary": h.summary,
                "confidence": h.confidence,
                "supporting": list(h.supporting),
                "contradicting": list(h.contradicting),
            }
            for h in answer.hypotheses
        ],
        "not_in_evidence": list(answer.not_in_evidence),
    }
    return json.dumps(payload, indent=2)