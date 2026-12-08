"""Human-readable desk ticket references (e.g. FD-2026-0001)."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone

_REF_PATTERN = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*)-(\d{4})-(\d+)$")


def normalize_desk_ref(raw: str) -> str:
    """Uppercase prefix segment; keep year and sequence as digits."""
    text = raw.strip()
    match = _REF_PATTERN.match(text)
    if not match:
        return text.upper()
    prefix, year, seq = match.groups()
    width = max(4, len(seq))
    return f"{prefix.upper()}-{year}-{int(seq):0{width}d}"


def next_desk_ref(conn: sqlite3.Connection, prefix: str) -> str:
    year = datetime.now(timezone.utc).year
    clean_prefix = prefix.strip().upper() or "FD"
    row = conn.execute(
        "SELECT last_num FROM ticket_ref_seq WHERE year = ?",
        (year,),
    ).fetchone()
    if row is None:
        next_num = _seed_year_counter(conn, year, clean_prefix)
    else:
        next_num = int(row["last_num"]) + 1
    conn.execute(
        """
        INSERT INTO ticket_ref_seq (year, last_num) VALUES (?, ?)
        ON CONFLICT(year) DO UPDATE SET last_num = excluded.last_num
        """,
        (year, next_num),
    )
    return f"{clean_prefix}-{year}-{next_num:04d}"


def _seed_year_counter(conn: sqlite3.Connection, year: int, prefix: str) -> int:
    """Start after any desk_ref values already stored for this year."""
    rows = conn.execute(
        "SELECT desk_ref FROM tickets WHERE desk_ref IS NOT NULL",
    ).fetchall()
    highest = 0
    prefix_dash = f"{prefix}-"
    for row in rows:
        ref = row["desk_ref"]
        if not ref:
            continue
        match = _REF_PATTERN.match(ref)
        if not match:
            continue
        ref_prefix, ref_year, seq = match.groups()
        if ref_prefix.upper() != prefix or int(ref_year) != year:
            continue
        highest = max(highest, int(seq))
    return highest + 1 if highest else 1