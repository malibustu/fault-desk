# Block 6: EVS log parser plugins

## Goal
On `ticket attach`, parse text logs into structured rows (job id, stage, severity) and index them for ticket-scoped RAG — deterministic, no LLM.

## Parsers
| Name | When |
|------|------|
| `evs_map` | `--product` is `xt_via`, `live_production`, `xsquare`, `ipdirector`, `evs`, or `map` |
| `generic` | any other / untagged text log |

## Commands
```bash
python3 -m fault_desk ticket attach <id> /path/to/file.log --product xt_via
# stderr: parsed_events	N	parser	evs_map

python3 -m fault_desk ticket show <id>
# archives line includes parsed_lines=N
```

## How to test
```bash
make test
make smoke   # optional Ollama
```

Synthetic fixture: `tests/fixtures/evs_ingest_fail.log`.

## Design
- SQLite table `archive_log_events` + FTS5 for search.
- `ticket ask` searches parsed index first; falls back to raw line scan if empty (old uploads).
- Re-attach a file to rebuild its index.