"""SQLite + FTS5 index for parsed log events per archive."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fault_desk.archives.models import ArchiveRecord
from fault_desk.parsers.models import ParsedLogEvent, ParseSummary
from fault_desk.parsers.registry import parse_archive_file
from fault_desk.rag.evidence import EvidenceChunk, log_evidence_id


class LogEventStore:
    def __init__(self, db_path: Path) -> None:
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS archive_log_events (
                archive_id TEXT NOT NULL,
                line_number INTEGER NOT NULL,
                severity TEXT,
                stage TEXT,
                job_id TEXT,
                message TEXT NOT NULL,
                excerpt TEXT NOT NULL,
                PRIMARY KEY (archive_id, line_number)
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS archive_log_events_fts USING fts5(
                message,
                stage,
                job_id,
                archive_id UNINDEXED,
                line_number UNINDEXED,
                tokenize='unicode61'
            );
            """
        )
        self._conn.commit()

    def index_archive(
        self,
        record: ArchiveRecord,
        *,
        product_tags: tuple[str, ...] | None = None,
    ) -> ParseSummary:
        events, summary = parse_archive_file(
            record.storage_path,
            product_tag=record.product_tag,
            product_tags=product_tags,
        )
        if summary.parser_name == "skip":
            return summary
        self._delete_archive(record.id)
        for event in events:
            self._insert_event(record.id, event)
        self._conn.commit()
        return summary

    def search_archives(
        self,
        question: str,
        archives: list[ArchiveRecord],
        *,
        limit: int = 12,
    ) -> list[EvidenceChunk]:
        if not archives:
            return []
        archive_ids = [str(record.id) for record in archives]
        name_by_id = {str(record.id): record.original_name for record in archives}
        tokens = _fts_tokens(question)
        if not tokens:
            return self._recent_errors(archive_ids, name_by_id, limit=limit)
        query = " OR ".join(f'"{token}"' for token in tokens)
        placeholders = ",".join("?" * len(archive_ids))
        sql = f"""
            SELECT e.archive_id, e.line_number, e.excerpt, e.message, e.severity, e.stage
            FROM archive_log_events_fts AS f
            JOIN archive_log_events AS e
              ON e.archive_id = f.archive_id AND e.line_number = f.line_number
            WHERE archive_log_events_fts MATCH ?
              AND e.archive_id IN ({placeholders})
            LIMIT ?
        """
        rows = self._conn.execute(sql, (query, *archive_ids, limit)).fetchall()
        return [_row_to_chunk(row, name_by_id.get(row["archive_id"], "log")) for row in rows]

    def event_count(self, archive_id: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS c FROM archive_log_events WHERE archive_id = ?",
            (archive_id,),
        ).fetchone()
        return int(row["c"]) if row else 0

    def _delete_archive(self, archive_id: str) -> None:
        self._conn.execute(
            "DELETE FROM archive_log_events_fts WHERE archive_id = ?",
            (archive_id,),
        )
        self._conn.execute(
            "DELETE FROM archive_log_events WHERE archive_id = ?",
            (archive_id,),
        )

    def _insert_event(self, archive_id: str, event: ParsedLogEvent) -> None:
        self._conn.execute(
            """
            INSERT INTO archive_log_events (
                archive_id, line_number, severity, stage, job_id, message, excerpt
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                archive_id,
                event.line_number,
                event.severity,
                event.stage,
                event.job_id,
                event.message,
                event.excerpt,
            ),
        )
        self._conn.execute(
            """
            INSERT INTO archive_log_events_fts (
                message, stage, job_id, archive_id, line_number
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                event.message,
                event.stage or "",
                event.job_id or "",
                archive_id,
                event.line_number,
            ),
        )

    def _recent_errors(
        self,
        archive_ids: list[str],
        name_by_id: dict[str, str],
        *,
        limit: int,
    ) -> list[EvidenceChunk]:
        placeholders = ",".join("?" * len(archive_ids))
        sql = f"""
            SELECT archive_id, line_number, excerpt, message, severity, stage
            FROM archive_log_events
            WHERE archive_id IN ({placeholders})
              AND (
                severity IS NOT NULL
                OR lower(message) LIKE '%fail%'
                OR lower(message) LIKE '%error%'
              )
            ORDER BY line_number
            LIMIT ?
        """
        rows = self._conn.execute(sql, (*archive_ids, limit)).fetchall()
        if rows:
            return [
                _row_to_chunk(row, name_by_id.get(row["archive_id"], "log"))
                for row in rows
            ]
        return self._any_lines(archive_ids, name_by_id, limit=limit)

    def _any_lines(
        self,
        archive_ids: list[str],
        name_by_id: dict[str, str],
        *,
        limit: int,
    ) -> list[EvidenceChunk]:
        placeholders = ",".join("?" * len(archive_ids))
        sql = f"""
            SELECT archive_id, line_number, excerpt, message, severity, stage
            FROM archive_log_events
            WHERE archive_id IN ({placeholders})
            ORDER BY line_number
            LIMIT ?
        """
        rows = self._conn.execute(sql, (*archive_ids, limit)).fetchall()
        return [
            _row_to_chunk(row, name_by_id.get(row["archive_id"], "log"))
            for row in rows
        ]


def _row_to_chunk(row: sqlite3.Row, original_name: str) -> EvidenceChunk:
    archive_id = row["archive_id"]
    line_no = row["line_number"]
    label_parts = [f"{original_name}:{line_no}"]
    if row["stage"]:
        label_parts.append(f"stage={row['stage']}")
    if row["severity"]:
        label_parts.append(row["severity"])
    return EvidenceChunk(
        evidence_id=log_evidence_id(archive_id, line_no),
        source="log",
        label=" ".join(label_parts),
        excerpt=row["excerpt"] or row["message"],
    )


def _fts_tokens(question: str) -> list[str]:
    import re

    raw = re.findall(r"[\w][\w.-]*", question.lower(), flags=re.UNICODE)
    tokens: list[str] = []
    for token in raw:
        if token.isdigit() or len(token) >= 3:
            tokens.append(token)
    return tokens