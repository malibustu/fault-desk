"""Manual library in SQLite with FTS5 full-text search."""

from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fault_desk.manuals.extract import ManualExtractError, extract_pages
from fault_desk.manuals.title import derive_manual_title
from fault_desk.manuals.models import ManualDocument, ManualSearchHit


class ManualStore:
    def __init__(self, db_path: Path, manuals_dir: Path) -> None:
        self._db_path = db_path
        self._manuals_dir = manuals_dir
        self._manuals_dir.mkdir(parents=True, exist_ok=True)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS manuals (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                product_tag TEXT,
                storage_path TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                page_count INTEGER NOT NULL,
                imported_at TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS manual_fts USING fts5(
                body,
                manual_id UNINDEXED,
                page_number UNINDEXED,
                title UNINDEXED,
                product_tag UNINDEXED,
                tokenize='unicode61'
            );
            """
        )
        self._conn.commit()

    def import_pdf(
        self,
        source: Path,
        *,
        title: str | None = None,
        product_tag: str | None = None,
    ) -> ManualDocument:
        if not source.is_file():
            raise FileNotFoundError(source)
        digest, size = _sha256_file(source)
        if size == 0:
            raise ManualExtractError("PDF is empty")

        manual_id = uuid.uuid4().hex
        dest_dir = self._manuals_dir / manual_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / source.name
        shutil.copy2(source, dest_file)

        pages = extract_pages(dest_file)
        doc_title = title.strip() if title and title.strip() else derive_manual_title(source)
        imported_at = datetime.now(timezone.utc)
        record = ManualDocument(
            id=manual_id,
            title=doc_title,
            product_tag=product_tag,
            storage_path=dest_file,
            sha256=digest,
            page_count=len(pages),
            imported_at=imported_at,
        )
        self._conn.execute(
            """
            INSERT INTO manuals (id, title, product_tag, storage_path, sha256, page_count, imported_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.id,
                record.title,
                record.product_tag,
                str(record.storage_path),
                record.sha256,
                record.page_count,
                record.imported_at.isoformat(),
            ),
        )
        for page in pages:
            if not page.text:
                continue
            self._conn.execute(
                """
                INSERT INTO manual_fts (body, manual_id, page_number, title, product_tag)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    page.text,
                    record.id,
                    page.page_number,
                    record.title,
                    record.product_tag or "",
                ),
            )
        self._conn.commit()
        return record

    def list_documents(self) -> list[ManualDocument]:
        rows = self._conn.execute(
            "SELECT * FROM manuals ORDER BY imported_at DESC",
        ).fetchall()
        return [_row_to_manual(row) for row in rows]

    def list_documents_sorted(self) -> list[ManualDocument]:
        rows = self._conn.execute(
            """
            SELECT * FROM manuals
            ORDER BY COALESCE(product_tag, ''), title COLLATE NOCASE
            """,
        ).fetchall()
        return [_row_to_manual(row) for row in rows]

    def get_document(self, manual_id: str) -> ManualDocument | None:
        row = self._conn.execute(
            "SELECT * FROM manuals WHERE id = ?",
            (manual_id,),
        ).fetchone()
        if row is None:
            return None
        return _row_to_manual(row)

    def list_page_numbers(self, manual_id: str) -> list[int]:
        rows = self._conn.execute(
            """
            SELECT DISTINCT page_number FROM manual_fts
            WHERE manual_id = ?
            ORDER BY page_number
            """,
            (manual_id,),
        ).fetchall()
        return [int(row["page_number"]) for row in rows]

    def page_excerpt(self, manual_id: str, page_number: int, *, max_chars: int = 2000) -> str:
        row = self._conn.execute(
            """
            SELECT body FROM manual_fts
            WHERE manual_id = ? AND page_number = ?
            LIMIT 1
            """,
            (manual_id, page_number),
        ).fetchone()
        if row is None:
            return ""
        body = row["body"]
        if len(body) <= max_chars:
            return body
        return body[:max_chars] + "…"

    def search(
        self,
        query: str,
        *,
        product_tag: str | None = None,
        limit: int = 20,
    ) -> list[ManualSearchHit]:
        fts_query = _fts_query(query)
        if not fts_query:
            return []

        sql = """
            SELECT manual_id, page_number, title, product_tag,
                   snippet(manual_fts, 0, '[[', ']]', '…', 24) AS snip,
                   bm25(manual_fts) AS rank
            FROM manual_fts
            WHERE manual_fts MATCH ?
        """
        params: list[object] = [fts_query]
        if product_tag:
            sql += " AND product_tag = ?"
            params.append(product_tag)
        sql += " ORDER BY rank LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [
            ManualSearchHit(
                manual_id=row["manual_id"],
                title=row["title"],
                product_tag=row["product_tag"] or None,
                page_number=row["page_number"],
                snippet=row["snip"],
            )
            for row in rows
        ]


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


def _row_to_manual(row: sqlite3.Row) -> ManualDocument:
    return ManualDocument(
        id=row["id"],
        title=row["title"],
        product_tag=row["product_tag"],
        storage_path=Path(row["storage_path"]),
        sha256=row["sha256"],
        page_count=row["page_count"],
        imported_at=datetime.fromisoformat(row["imported_at"]),
    )


def _fts_query(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    tokens = re.findall(r"[\w][\w.-]*", cleaned, flags=re.UNICODE)
    if not tokens:
        return ""
    # AND each token so multi-word queries narrow results.
    return " ".join(f'"{token}"' if "-" in token else token for token in tokens)