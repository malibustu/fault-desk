"""Per-page vector index for semantic manual search (Ollama embeddings)."""

from __future__ import annotations

import array
import math
import sqlite3
import struct
from dataclasses import dataclass

from fault_desk.config import DeskConfig
from fault_desk.llm.ollama_embed import OllamaEmbedError, embed_texts
from fault_desk.manuals.store import ManualStore

_MAX_EMBED_CHARS = 6_000
_EMBED_BATCH = 32


@dataclass(frozen=True)
class VectorSearchHit:
    manual_id: str
    page_number: int
    title: str
    product_tag: str | None
    score: float


def ensure_embedding_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS manual_page_embeddings (
            manual_id TEXT NOT NULL,
            page_number INTEGER NOT NULL,
            title TEXT NOT NULL,
            product_tag TEXT,
            model TEXT NOT NULL,
            dims INTEGER NOT NULL,
            vector BLOB NOT NULL,
            PRIMARY KEY (manual_id, page_number)
        )
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_manual_page_embeddings_product
        ON manual_page_embeddings(product_tag)
        """
    )
    conn.commit()


def embedding_stats(conn: sqlite3.Connection) -> tuple[int, int]:
    row = conn.execute(
        """
        SELECT COUNT(*) AS pages, COUNT(DISTINCT manual_id) AS manuals
        FROM manual_page_embeddings
        """
    ).fetchone()
    if row is None:
        return 0, 0
    return int(row["pages"]), int(row["manuals"])


def index_manual(
    store: ManualStore,
    manual_id: str,
    *,
    host: str,
    model: str,
    embed_fn=embed_texts,
) -> int:
    """Embed all FTS pages for one manual. Returns page count indexed."""
    conn = store._conn  # noqa: SLF001 — shared sqlite handle with ManualStore
    ensure_embedding_schema(conn)
    rows = conn.execute(
        """
        SELECT body, page_number, title, product_tag
        FROM manual_fts
        WHERE manual_id = ?
        ORDER BY page_number
        """,
        (manual_id,),
    ).fetchall()
    if not rows:
        return 0
    conn.execute("DELETE FROM manual_page_embeddings WHERE manual_id = ?", (manual_id,))
    indexed = 0
    batch_texts: list[str] = []
    batch_meta: list[tuple[int, str, str | None]] = []

    def flush() -> None:
        nonlocal indexed
        if not batch_texts:
            return
        vectors = embed_fn(host, model, batch_texts)
        for (page_number, title, product_tag), vec in zip(batch_meta, vectors, strict=True):
            conn.execute(
                """
                INSERT INTO manual_page_embeddings
                (manual_id, page_number, title, product_tag, model, dims, vector)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    manual_id,
                    page_number,
                    title,
                    product_tag or None,
                    model,
                    len(vec),
                    _pack_vector(vec),
                ),
            )
            indexed += 1
        batch_texts.clear()
        batch_meta.clear()

    for row in rows:
        body = row["body"] or ""
        title = row["title"] or ""
        product_tag = row["product_tag"] or None
        text = _embed_document(title, product_tag, body)
        batch_texts.append(text)
        batch_meta.append((int(row["page_number"]), title, product_tag))
        if len(batch_texts) >= _EMBED_BATCH:
            flush()
    flush()
    conn.commit()
    return indexed


def try_index_manual(
    cfg: DeskConfig,
    store: ManualStore,
    manual_id: str,
    *,
    embed_fn=embed_texts,
) -> int:
    """Best-effort embed after import; returns 0 when offline or Ollama embed fails."""
    if cfg.offline:
        return 0
    try:
        return index_manual(
            store,
            manual_id,
            host=cfg.ollama_host,
            model=cfg.ollama_embed_model,
            embed_fn=embed_fn,
        )
    except OllamaEmbedError:
        return 0


def index_all_manuals(cfg: DeskConfig, store: ManualStore, *, embed_fn=embed_texts) -> tuple[int, int]:
    """Embed every manual in the library. Returns (manuals, pages)."""
    docs = store.list_documents()
    total_pages = 0
    for doc in docs:
        total_pages += index_manual(
            store,
            doc.id,
            host=cfg.ollama_host,
            model=cfg.ollama_embed_model,
            embed_fn=embed_fn,
        )
    return len(docs), total_pages


def vector_search(
    store: ManualStore,
    query_vector: list[float],
    *,
    product_tag: str | None = None,
    limit: int = 16,
    model: str | None = None,
) -> list[VectorSearchHit]:
    conn = store._conn  # noqa: SLF001
    ensure_embedding_schema(conn)
    sql = "SELECT manual_id, page_number, title, product_tag, vector FROM manual_page_embeddings WHERE 1=1"
    params: list[object] = []
    if model:
        sql += " AND model = ?"
        params.append(model)
    if product_tag:
        sql += " AND product_tag = ?"
        params.append(product_tag)
    rows = conn.execute(sql, params).fetchall()
    if not rows:
        return []

    query = _pack_vector(query_vector)
    q_arr = _unpack_vector(query, len(query_vector))
    scored: list[VectorSearchHit] = []
    for row in rows:
        vec = row["vector"]
        dims = len(vec) // 4
        if dims != len(query_vector):
            continue
        v_arr = _unpack_vector(vec, dims)
        score = _cosine(q_arr, v_arr)
        if score <= 0.0:
            continue
        scored.append(
            VectorSearchHit(
                manual_id=row["manual_id"],
                page_number=int(row["page_number"]),
                title=row["title"],
                product_tag=row["product_tag"] or None,
                score=score,
            )
        )
    scored.sort(key=lambda hit: hit.score, reverse=True)
    return scored[:limit]


def embed_question(
    cfg: DeskConfig,
    question: str,
    *,
    embed_fn=embed_texts,
) -> list[float]:
    fn = embed_fn if embed_fn is not None else embed_texts
    vectors = fn(cfg.ollama_host, cfg.ollama_embed_model, [question.strip()])
    return vectors[0]


def _embed_document(title: str, product_tag: str | None, body: str) -> str:
    prefix = f"title: {title}\n"
    if product_tag:
        prefix += f"product: {product_tag}\n"
    prefix += "text:\n"
    room = max(0, _MAX_EMBED_CHARS - len(prefix))
    return prefix + body[:room]


def _pack_vector(values: list[float]) -> bytes:
    return struct.pack(f"{len(values)}f", *values)


def _unpack_vector(blob: bytes, dims: int) -> array.array:
    return array.array("f", struct.unpack(f"{dims}f", blob))


def _cosine(a: array.array, b: array.array) -> float:
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b, strict=True):
        dot += x * y
        na += x * x
        nb += y * y
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (math.sqrt(na) * math.sqrt(nb))