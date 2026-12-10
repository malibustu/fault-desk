"""Persist ticket ask results for ServiceNow copy/paste."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fault_desk.rag.schema import AskAnswer, parse_ask_answer
from fault_desk.tickets.models import TicketId


@dataclass(frozen=True)
class AskRecord:
    id: str
    ticket_id: TicketId
    question: str
    answer: AskAnswer
    created_at: datetime


class AskStore:
    def __init__(self, db_path) -> None:
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ticket_asks (
                id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                question TEXT NOT NULL,
                answer_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def save(self, ticket_id: TicketId, answer: AskAnswer) -> AskRecord:
        ask_id = uuid.uuid4().hex
        created = datetime.now(timezone.utc)
        payload = _answer_to_dict(answer)
        self._conn.execute(
            """
            INSERT INTO ticket_asks (id, ticket_id, question, answer_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                ask_id,
                ticket_id,
                answer.question,
                json.dumps(payload),
                created.isoformat(),
            ),
        )
        self._conn.commit()
        return AskRecord(
            id=ask_id,
            ticket_id=ticket_id,
            question=answer.question,
            answer=answer,
            created_at=created,
        )

    def list_for_ticket(self, ticket_id: TicketId) -> list[AskRecord]:
        rows = self._conn.execute(
            """
            SELECT * FROM ticket_asks
            WHERE ticket_id = ?
            ORDER BY created_at DESC
            """,
            (ticket_id,),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def list_for_ticket_chronological(self, ticket_id: TicketId) -> list[AskRecord]:
        rows = self._conn.execute(
            """
            SELECT * FROM ticket_asks
            WHERE ticket_id = ?
            ORDER BY created_at ASC
            """,
            (ticket_id,),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def get(self, ask_id: str) -> AskRecord | None:
        row = self._conn.execute(
            "SELECT * FROM ticket_asks WHERE id = ?",
            (ask_id,),
        ).fetchone()
        if row is None:
            return None
        return _row_to_record(row)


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


def _row_to_record(row: sqlite3.Row) -> AskRecord:
    raw = json.loads(row["answer_json"])
    allowed = _evidence_ids_in_raw(raw)
    answer = parse_ask_answer(raw, allowed_evidence=allowed)
    return AskRecord(
        id=row["id"],
        ticket_id=TicketId(row["ticket_id"]),
        question=row["question"],
        answer=answer,
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _evidence_ids_in_raw(raw: dict) -> frozenset[str]:
    ids: set[str] = set()
    for item in raw.get("hypotheses") or []:
        if isinstance(item, dict):
            ids.update(item.get("supporting") or [])
            ids.update(item.get("contradicting") or [])
    return frozenset(ids)