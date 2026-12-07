"""SQLite ticket store — migrates to Postgres without changing models."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from fault_desk.tickets.models import Ticket, TicketId, TicketStatus, utc_now


class TicketStore:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                servicenow_inc TEXT,
                servicenow_sys_id TEXT,
                owner TEXT
            )
            """
        )
        self._conn.commit()

    def create(
        self,
        title: str,
        *,
        servicenow_inc: str | None = None,
        servicenow_sys_id: str | None = None,
        owner: str | None = None,
    ) -> Ticket:
        ticket = Ticket(
            id=TicketId(uuid.uuid4().hex),
            title=title,
            status=TicketStatus.OPEN,
            created_at=utc_now(),
            servicenow_inc=servicenow_inc,
            servicenow_sys_id=servicenow_sys_id,
            owner=owner,
        )
        self._conn.execute(
            """
            INSERT INTO tickets (id, title, status, created_at, servicenow_inc, servicenow_sys_id, owner)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket.id,
                ticket.title,
                ticket.status.value,
                ticket.created_at.isoformat(),
                ticket.servicenow_inc,
                ticket.servicenow_sys_id,
                ticket.owner,
            ),
        )
        self._conn.commit()
        return ticket

    def get(self, ticket_id: TicketId) -> Ticket | None:
        row = self._conn.execute(
            "SELECT * FROM tickets WHERE id = ?",
            (ticket_id,),
        ).fetchone()
        if row is None:
            return None
        return _row_to_ticket(row)

    def list_all(self) -> list[Ticket]:
        rows = self._conn.execute(
            "SELECT * FROM tickets ORDER BY created_at DESC",
        ).fetchall()
        return [_row_to_ticket(row) for row in rows]


def _row_to_ticket(row: sqlite3.Row) -> Ticket:
    created = datetime.fromisoformat(row["created_at"])
    return Ticket(
        id=TicketId(row["id"]),
        title=row["title"],
        status=TicketStatus(row["status"]),
        created_at=created,
        servicenow_inc=row["servicenow_inc"],
        servicenow_sys_id=row["servicenow_sys_id"],
        owner=row["owner"],
    )