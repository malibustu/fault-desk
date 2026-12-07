"""Store archive bytes under data/archives/{id}/ — metadata in SQLite."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fault_desk.archives.models import ArchiveRecord
from fault_desk.tickets.models import ArchiveId, TicketId


class ArchiveStore:
    def __init__(self, db_path: Path, archives_dir: Path) -> None:
        self._db_path = db_path
        self._archives_dir = archives_dir
        self._archives_dir.mkdir(parents=True, exist_ok=True)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS archives (
                id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                original_name TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                byte_size INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL,
                product_tag TEXT
            )
            """
        )
        self._conn.commit()

    def register_file(
        self,
        ticket_id: TicketId,
        source: Path,
        *,
        product_tag: str | None = None,
    ) -> ArchiveRecord:
        if not source.is_file():
            raise FileNotFoundError(f"No file at {source}")
        archive_id = ArchiveId(uuid.uuid4().hex)
        dest_dir = self._archives_dir / archive_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / source.name
        shutil.copy2(source, dest_file)
        digest, size = _sha256_file(dest_file)
        record = ArchiveRecord(
            id=archive_id,
            ticket_id=ticket_id,
            storage_path=dest_file,
            original_name=source.name,
            sha256=digest,
            byte_size=size,
            uploaded_at=datetime.now(timezone.utc),
            product_tag=product_tag,
        )
        self._conn.execute(
            """
            INSERT INTO archives (
                id, ticket_id, storage_path, original_name, sha256, byte_size, uploaded_at, product_tag
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.id,
                record.ticket_id,
                str(record.storage_path),
                record.original_name,
                record.sha256,
                record.byte_size,
                record.uploaded_at.isoformat(),
                record.product_tag,
            ),
        )
        self._conn.commit()
        return record

    def list_for_ticket(self, ticket_id: TicketId) -> list[ArchiveRecord]:
        rows = self._conn.execute(
            "SELECT * FROM archives WHERE ticket_id = ? ORDER BY uploaded_at",
            (ticket_id,),
        ).fetchall()
        return [_row_to_record(row) for row in rows]


def _sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            h.update(chunk)
    return h.hexdigest(), size


def _row_to_record(row: sqlite3.Row) -> ArchiveRecord:
    return ArchiveRecord(
        id=ArchiveId(row["id"]),
        ticket_id=TicketId(row["ticket_id"]),
        storage_path=Path(row["storage_path"]),
        original_name=row["original_name"],
        sha256=row["sha256"],
        byte_size=row["byte_size"],
        uploaded_at=datetime.fromisoformat(row["uploaded_at"]),
        product_tag=row["product_tag"],
    )