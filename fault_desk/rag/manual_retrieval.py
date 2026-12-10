"""Hybrid FTS + vector retrieval for the manual library."""

from __future__ import annotations

import re
from dataclasses import dataclass

from fault_desk.config import DeskConfig
from fault_desk.llm.ollama_embed import OllamaEmbedError
from fault_desk.manuals.embed_index import embed_question, vector_search
from fault_desk.manuals.models import ManualSearchHit
from fault_desk.manuals.store import ManualStore
from fault_desk.rag.evidence import EvidenceChunk, manual_evidence_id

_MAX_HITS = 18
_RRF_K = 60

_EXTRA_FTS_TERMS: dict[str, tuple[str, ...]] = {
    "upgrade": ("installer", "install", "light", "minor", "migration", "release"),
    "upgrading": ("installer", "install", "light", "minor"),
    "update": ("installer", "install", "patch"),
}


@dataclass(frozen=True)
class ManualRetrievalHit:
    manual_id: str
    page_number: int
    title: str
    product_tag: str | None
    snippet: str
    sources: tuple[str, ...]
    rank_score: float


def retrieve_manual_library(
    question: str,
    manual_store: ManualStore,
    *,
    cfg: DeskConfig | None = None,
    product_tag: str | None = None,
    embed_fn=None,
) -> list[EvidenceChunk]:
    hits = plan_manual_retrieval(
        question,
        manual_store,
        cfg=cfg,
        product_tag=product_tag,
        embed_fn=embed_fn,
    )
    chunks: list[EvidenceChunk] = []
    for hit in hits:
        body = manual_store.page_excerpt(hit.manual_id, hit.page_number)
        excerpt = body or hit.snippet
        chunks.append(
            EvidenceChunk(
                evidence_id=manual_evidence_id(hit.manual_id, hit.page_number),
                source="manual",
                label=f"{hit.title} p.{hit.page_number}",
                excerpt=excerpt,
            )
        )
    return chunks


def plan_manual_retrieval(
    question: str,
    manual_store: ManualStore,
    *,
    cfg: DeskConfig | None = None,
    product_tag: str | None = None,
    embed_fn=None,
) -> list[ManualRetrievalHit]:
    fts_ranked = _fts_hits(question, manual_store, product_tag=product_tag)
    vector_ranked: list[ManualSearchHit] = []
    if cfg is not None and not cfg.offline:
        vector_ranked = _vector_hits(
            question,
            manual_store,
            cfg=cfg,
            product_tag=product_tag,
            embed_fn=embed_fn,
        )
    merged = _merge_hits(fts_ranked, vector_ranked, manual_store)
    return merged[:_MAX_HITS]


def _fts_hits(
    question: str,
    manual_store: ManualStore,
    *,
    product_tag: str | None,
) -> list[ManualSearchHit]:
    hits = manual_store.search(question, product_tag=product_tag, limit=_MAX_HITS)
    if hits:
        return hits
    seen: set[tuple[str, int]] = set()
    merged: list[ManualSearchHit] = []
    for token in _query_tokens(question):
        for hit in manual_store.search(token, product_tag=product_tag, limit=6):
            key = (hit.manual_id, hit.page_number)
            if key in seen:
                continue
            seen.add(key)
            merged.append(hit)
            if len(merged) >= _MAX_HITS:
                return merged
    for token in _query_tokens(question):
        for extra in _EXTRA_FTS_TERMS.get(token, ()):
            for hit in manual_store.search(extra, product_tag=product_tag, limit=4):
                key = (hit.manual_id, hit.page_number)
                if key in seen:
                    continue
                seen.add(key)
                merged.append(hit)
                if len(merged) >= _MAX_HITS:
                    return merged
    return merged


def _vector_hits(
    question: str,
    manual_store: ManualStore,
    *,
    cfg: DeskConfig,
    product_tag: str | None,
    embed_fn,
) -> list[ManualSearchHit]:
    try:
        query_vec = embed_question(cfg, question, embed_fn=embed_fn)
    except OllamaEmbedError:
        return []
    raw = vector_search(
        manual_store,
        query_vec,
        product_tag=product_tag,
        limit=_MAX_HITS,
        model=cfg.ollama_embed_model,
    )
    hits: list[ManualSearchHit] = []
    for item in raw:
        snippet = manual_store.page_excerpt(item.manual_id, item.page_number, max_chars=240)
        hits.append(
            ManualSearchHit(
                manual_id=item.manual_id,
                title=item.title,
                product_tag=item.product_tag,
                page_number=item.page_number,
                snippet=snippet or f"(page {item.page_number})",
            )
        )
    return hits


def _merge_hits(
    fts_hits: list[ManualSearchHit],
    vector_hits: list[ManualSearchHit],
    manual_store: ManualStore,
) -> list[ManualRetrievalHit]:
    scores: dict[tuple[str, int], float] = {}
    meta: dict[tuple[str, int], ManualSearchHit] = {}
    sources: dict[tuple[str, int], set[str]] = {}

    def bump(hit: ManualSearchHit, rank: int, kind: str, weight: float = 1.0) -> None:
        key = (hit.manual_id, hit.page_number)
        scores[key] = scores.get(key, 0.0) + weight * (1.0 / (_RRF_K + rank))
        meta.setdefault(key, hit)
        sources.setdefault(key, set()).add(kind)

    for rank, hit in enumerate(fts_hits, start=1):
        bump(hit, rank, "keyword")
    for rank, hit in enumerate(vector_hits, start=1):
        bump(hit, rank, "semantic", weight=1.15)

    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    out: list[ManualRetrievalHit] = []
    for key, score in ordered:
        hit = meta[key]
        snippet = hit.snippet
        if not snippet:
            snippet = manual_store.page_excerpt(hit.manual_id, hit.page_number, max_chars=200)
        out.append(
            ManualRetrievalHit(
                manual_id=hit.manual_id,
                page_number=hit.page_number,
                title=hit.title,
                product_tag=hit.product_tag,
                snippet=snippet,
                sources=tuple(sorted(sources[key])),
                rank_score=score,
            )
        )
    return out


def _query_tokens(question: str) -> list[str]:
    raw = re.findall(r"\w+", question.lower(), flags=re.UNICODE)
    tokens: list[str] = []
    for token in raw:
        if token.isdigit() or len(token) >= 3:
            tokens.append(token)
    return tokens[:10]