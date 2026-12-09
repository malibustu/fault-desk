# Block 12: Library UX + manual Q&A

## Manual library
- Default **browse by product tag**: collapsed rows (click ▶ to expand manuals).
- **Flat table view** link for sort/edit-tag workflow.

## Reader
- Detects section headings, numbered sections, and bullet lists for human reading.
- RAG still uses plain extracted text in the database.

## Ask without a ticket (offline)
- Web: **Manuals → Ask across all manuals** (`/manuals/ask`)
- CLI: `manual ask "How do I configure …" [--product TAG]`
- Uses **Ollama only** — same `ollama_model` as ticket ask; no cloud LLM.

## Test
`make test`