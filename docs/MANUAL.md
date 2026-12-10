# fault_desk manual

## Using the venv on Mac

After `make setup`, use the project interpreter so **pymupdf** is available:

```bash
source .venv/bin/activate
# or: ./scripts/fd ticket list
```

Edit **`fault-desk.json`** in an editor (not the shell). Set `ollama_model` to an exact name from `ollama list`.

## Block 0 (current)

### Commands
| Command | Purpose |
|---------|---------|
| `make setup` | Python venv + pytest |
| `python3 -m fault_desk init` | Create `fault-desk.json` and `data/` tree |
| `make run` | Start web desk at http://127.0.0.1:8780/ |
| `make doctor` | RAM, disk, SQLite, optional Ollama |
| `make test` | Unit tests |
| `ticket create` | New ticket; prints `desk_ref`, hex `id`, title (`--inc`, `--sys-id`) |
| `ticket attach` | Copy file into archive store |
| `ticket list` | All tickets (`desk_ref` column), newest first |
| `ticket show <id>` | Details by hex id **or** desk ref (e.g. `FD-2026-0001`) |
| `ticket reindex <id>` | Rebuild log parser index for all archives on a ticket |
| `manual import <pdf>` | Add one PDF (`--product`; title from file/metadata) |
| `manual import-dir <folder> --product TAG` | Bulk import all PDFs (`--recursive` optional) |
| `manual set-product <id> --product TAG` | Change product tag (reindexes search) |
| `manual list` | Imported manuals |
| `manual search <query>` | FTS5 search (`--product`, `--limit`) |
| `manual ask "…"` | RAG over all manuals (`--product`, `--json`) |
| `manual embed-all` | Build Ollama embeddings for every manual page (semantic search) |
| `manual embed <id>` | Embed one manual by hex id |
| `manual embed-status` | Count embedded pages/manuals |
| `ticket ask <id> "…"` | Ollama answer with hypotheses + citations (`--json`) |
| `ticket share <id>` | Generate vendor token + suggested URL |
| `desk` | Engineering + admin web UI (`--host`, `--port`, default 8780) |
| `serve` | Vendor read-only HTTP for `/v/<token>/` (default port 8765) |
| `ticket attach … --product` | Copies file; indexes log lines (`evs_map` or `generic` parser on stderr) |
| `ticket ask … --work-note` | Ask + print ServiceNow paste block; saves ask |
| `ticket work-note <id>` | Reprint latest work note (`--list`, `--ask-id`) |

### Config (`fault-desk.json`)
- `data_root` — portable path (copy whole tree to VM)
- `desk_ref_prefix` — human reference prefix (default `FD`)
- `admin_secret` — optional; protects `/admin` routes
- `product_tags` — list of product names for manuals/logs (editable in Admin UI)
- `ollama_host` — local inference endpoint
- `postgres_dsn` — optional, later block
- `offline` — skip Ollama HTTP check
- `ollama_model` — model tag for `ticket ask` and `manual ask` (must be pulled in Ollama)
- `ollama_embed_model` — embedding model for manual semantic search (default `nomic-embed-text`; run `ollama pull`)

### Manual library ask (hybrid retrieval)

1. Import PDFs and run `python3 -m fault_desk manual embed-all` once (new imports try to embed automatically).
2. In the desk UI open **Ask library** → **Preview evidence** to see keyword + semantic page picks.
3. Click **Ask with evidence** when the preview looks right.

### Mac → server migration (preview)
1. Stop app
2. Copy `data/` and `fault-desk.json`
3. Install Ollama + pull same model tags on server
4. Run `make doctor`