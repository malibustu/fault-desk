"""SQLite ticket store — migrates to Postgres without changing models."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from fault_desk.tickets.desk_ref import next_desk_ref, normalize_desk_ref
from fault_desk.tickets.models import Ticket, TicketId, TicketStatus, utc_now

_DEFAULT_REF_PREFIX = "FD"


class TicketStore:
    def __init__(self, db_path: Path, *, desk_ref_prefix: str = _DEFAULT_REF_PREFIX) -> None:
        self._db_path = db_path
        self._desk_ref_prefix = (desk_ref_prefix or _DEFAULT_REF_PREFIX).strip().upper()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._migrate_schema()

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
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ticket_ref_seq (
                year INTEGER PRIMARY KEY,
                last_num INTEGER NOT NULL
            )
            """
        )
        self._conn.commit()

    def _migrate_schema(self) -> None:
        columns = {
            row[1] for row in self._conn.execute("PRAGMA table_info(tickets)").fetchall()
        }
        if "vendor_token" not in columns:
            self._conn.execute("ALTER TABLE tickets ADD COLUMN vendor_token TEXT")
            self._conn.commit()
        if "desk_ref" not in columns:
            self._conn.execute("ALTER TABLE tickets ADD COLUMN desk_ref TEXT")
            self._conn.commit()
        self._conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_tickets_vendor_token ON tickets(vendor_token)"
        )
        self._conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_tickets_desk_ref ON tickets(desk_ref)"
        )
        self._conn.commit()
        self._backfill_desk_refs()

    def _backfill_desk_refs(self) -> None:
        rows = self._conn.execute(
            """
            SELECT id FROM tickets
            WHERE desk_ref IS NULL OR desk_ref = ''
            ORDER BY created_at ASC
            """
        ).fetchall()
        if not rows:
            return
        for row in rows:
            ref = next_desk_ref(self._conn, self._desk_ref_prefix)
            self._conn.execute(
                "UPDATE tickets SET desk_ref = ? WHERE id = ?",
                (ref, row["id"]),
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
        ticket_id = TicketId(uuid.uuid4().hex)
        desk_ref = next_desk_ref(self._conn, self._desk_ref_prefix)
        ticket = Ticket(
            id=ticket_id,
            title=title,
            status=TicketStatus.OPEN,
            created_at=utc_now(),
            desk_ref=desk_ref,
            servicenow_inc=servicenow_inc,
            servicenow_sys_id=servicenow_sys_id,
            owner=owner,
        )
        self._conn.execute(
            """
            INSERT INTO tickets (
                id, title, status, created_at, desk_ref,
                servicenow_inc, servicenow_sys_id, owner
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket.id,
                ticket.title,
                ticket.status.value,
                ticket.created_at.isoformat(),
                ticket.desk_ref,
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

    def get_by_desk_ref(self, desk_ref: str) -> Ticket | None:
        normalized = normalize_desk_ref(desk_ref)
        row = self._conn.execute(
            "SELECT * FROM tickets WHERE desk_ref = ?",
            (normalized,),
        ).fetchone()
        if row is None:
            return None
        return _row_to_ticket(row)

    def list_all(self) -> list[Ticket]:
        rows = self._conn.execute(
            "SELECT * FROM tickets ORDER BY created_at DESC",
        ).fetchall()
        return [_row_to_ticket(row) for row in rows]

    def get_by_vendor_token(self, token: str) -> Ticket | None:
        row = self._conn.execute(
            "SELECT * FROM tickets WHERE vendor_token = ?",
            (token,),
        ).fetchone()
        if row is None:
            return None
        return _row_to_ticket(row)

    def ensure_vendor_token(self, ticket_id: TicketId) -> str:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(ticket_id)
        if ticket.vendor_token:
            return ticket.vendor_token
        token = uuid.uuid4().hex
        self._conn.execute(
            "UPDATE tickets SET vendor_token = ? WHERE id = ?",
            (token, ticket_id),
        )
        self._conn.commit()
        return token


def _row_to_ticket(row: sqlite3.Row) -> Ticket:
    created = datetime.fromisoformat(row["created_at"])
    desk_ref = row["desk_ref"] if "desk_ref" in row.keys() else None
    return Ticket(
        id=TicketId(row["id"]),
        title=row["title"],
        status=TicketStatus(row["status"]),
        created_at=created,
        desk_ref=desk_ref,
        servicenow_inc=row["servicenow_inc"],
        servicenow_sys_id=row["servicenow_sys_id"],
        owner=row["owner"],
        vendor_token=row["vendor_token"] if "vendor_token" in row.keys() else None,
    )