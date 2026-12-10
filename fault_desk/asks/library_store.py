"""Persist manual-library Q&A (no ticket)."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fault_desk.rag.evidence import EvidenceChunk
from fault_desk.rag.schema import AskAnswer, SchemaError, parse_ask_answer


@dataclass(frozen=True)
class LibraryAskRecord:
    id: str
    question: str
    answer: AskAnswer
    product_scope: str | None
    evidence: tuple[EvidenceChunk, ...]
    created_at: datetime


class LibraryAskStore:
    def __init__(self, db_path) -> None:
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS manual_library_asks (
                id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                answer_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                product_scope TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def save(
        self,
        answer: AskAnswer,
        chunks: list[EvidenceChunk],
        *,
        product_scope: str | None,
    ) -> LibraryAskRecord:
        ask_id = uuid.uuid4().hex
        created = datetime.now(timezone.utc)
        self._conn.execute(
            """
            INSERT INTO manual_library_asks
            (id, question, answer_json, evidence_json, product_scope, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                ask_id,
                answer.question,
                json.dumps(_answer_to_dict(answer)),
                json.dumps([_chunk_to_dict(c) for c in chunks]),
                product_scope,
                created.isoformat(),
            ),
        )
        self._conn.commit()
        return LibraryAskRecord(
            id=ask_id,
            question=answer.question,
            answer=answer,
            product_scope=product_scope,
            evidence=tuple(chunks),
            created_at=created,
        )

    def list_chronological(self, *, limit: int = 40) -> list[LibraryAskRecord]:
        rows = self._conn.execute(
            """
            SELECT * FROM manual_library_asks
            ORDER BY created_at ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        records: list[LibraryAskRecord] = []
        for row in rows:
            try:
                records.append(_row_to_record(row))
            except (json.JSONDecodeError, SchemaError, KeyError, TypeError, ValueError):
                continue
        return records


def _answer_to_dict(answer: AskAnswer) -> dict:
    return {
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


def _chunk_to_dict(chunk: EvidenceChunk) -> dict:
    return {
        "evidence_id": chunk.evidence_id,
        "source": chunk.source,
        "label": chunk.label,
        "excerpt": chunk.excerpt,
    }


def _chunk_from_dict(raw: dict) -> EvidenceChunk:
    return EvidenceChunk(
        evidence_id=str(raw.get("evidence_id", "")),
        source=str(raw.get("source", "manual")),
        label=str(raw.get("label", "")),
        excerpt=str(raw.get("excerpt", "")),
    )


def _row_to_record(row: sqlite3.Row) -> LibraryAskRecord:
    raw = json.loads(row["answer_json"])
    allowed = _evidence_ids_in_raw(raw)
    answer = parse_ask_answer(raw, allowed_evidence=allowed)
    evidence_raw = json.loads(row["evidence_json"])
    chunks = tuple(_chunk_from_dict(item) for item in evidence_raw if isinstance(item, dict))
    scope = row["product_scope"]
    return LibraryAskRecord(
        id=row["id"],
        question=row["question"],
        answer=answer,
        product_scope=scope if scope else None,
        evidence=chunks,
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _evidence_ids_in_raw(raw: dict) -> frozenset[str]:
    ids: set[str] = set()
    for item in raw.get("hypotheses") or []:
        if isinstance(item, dict):
            ids.update(item.get("supporting") or [])
            ids.update(item.get("contradicting") or [])
    return frozenset(ids)