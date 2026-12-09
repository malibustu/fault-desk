# Block 12: Library UX + manual Q&A

## Manual library
- Default **browse by product tag**: collapsed rows (click ▶ to expand manuals).
- **Flat table view** link for sort/edit-tag workflow.

## Reader
- Detects section headings, numbered sections, and bullet lists for human reading.
- RAG still uses plain extracted text in the database.

## Ask without a ticket
- Web: **Manuals → Ask across all manuals** (`/manuals/ask`)
- CLI: `manual ask "How do I configure …" [--product TAG]`

## Gemini (optional)
In `fault-desk.json`:
```json
"llm_provider": "gemini",
"gemini_model": "gemini-2.0-flash"
```
Export **`GEMINI_API_KEY`** in the shell before `make run` (never commit the key).

Default remains **Ollama** for offline use.

## Test
`make test`