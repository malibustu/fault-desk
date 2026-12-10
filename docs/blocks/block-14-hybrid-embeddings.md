# Block 14 — Hybrid manual retrieval (FTS + embeddings)

## Goal

Improve manual library Q&A by merging keyword search (FTS5) with local Ollama embeddings, and let engineers **preview** which pages become evidence before calling the chat model.

## What was built

- `fault_desk/llm/ollama_embed.py` — `POST /api/embed` client.
- `fault_desk/manuals/embed_index.py` — per-page vectors in SQLite, `index_manual`, `embed-all`, `vector_search`, auto-index helper after import.
- `fault_desk/rag/manual_retrieval.py` — RRF merge, upgrade/query expansion, `plan_manual_retrieval` / `retrieve_manual_library`.
- Web `/manuals/ask` — **Preview evidence** (GET) then **Ask with evidence** (POST).
- CLI — `manual embed-all`, `manual embed <id>`, `manual embed-status`.
- Doctor — checks `ollama_embed_model` is pulled.
- Config — `ollama_embed_model` (default `nomic-embed-text`).

## How to run / test

1. Pull the embedding model once: `ollama pull nomic-embed-text`
2. Set `ollama_embed_model` in `fault-desk.json` if you use a different tag.
3. Backfill existing PDFs: `python3 -m fault_desk manual embed-all`
4. Open **Manuals → Ask library**, enter a question, choose a product tag if needed, click **Preview evidence**, then **Ask with evidence**.
5. `make test` — includes `tests/test_block14_embeddings.py`.

New imports (CLI or web) attempt embeddings automatically when Ollama is reachable and `offline` is false.

## Design decisions

- **RRF merge** instead of score normalisation — stable when FTS ranks and cosine scores live on different scales.
- **Slight semantic weight** (1.15×) so paraphrases surface installer/upgrade pages FTS misses.
- **Upgrade expansion** adds FTS tokens like `installer`, `light`, `migration` when the question mentions upgrade/update.
- **Brute-force vector scan** in SQLite — fine for pilot manual counts; swap for pgvector/SQLite-vec later if libraries grow.

## Teach-back Q&A

**Why preview?**  
So you can see whether retrieval found the right manual pages before spending time on a long Ollama answer.

**What if embeddings are empty?**  
Preview and ask still use FTS + expansions; run `manual embed-all` for semantic hits.

**Does ticket-scoped ask use embeddings?**  
Not in this block — only the manual library path uses hybrid retrieval.