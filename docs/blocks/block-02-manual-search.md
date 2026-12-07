# Block 2: PDF manual import and search

## Goal
Load PDF manuals into the local library and search page text without any LLM.

## What was built
- `manual import <pdf> [--product] [--title]` — copy PDF, extract text per page (PyMuPDF), index in SQLite FTS5
- `manual list` — imported documents
- `manual search <words> [--product] [--limit]` — ranked snippets with page numbers

## How to run / test
```bash
make setup
make test
python3 -m fault_desk manual import /path/to/manual.pdf --product xt_via
python3 -m fault_desk manual search "codec"
```

## Design decisions
- **FTS5** in the same `desk.sqlite3` as tickets — one file to migrate to a VM.
- **Empty pages skipped** in the index to save space.
- **Product tag** stored per manual and filterable on search; aligns with EVS MAP kit labels.