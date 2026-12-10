# Block 7: Desk reference + pilot UAT

## Goal
Short **human ticket reference** (default `FD-2026-0001`) alongside the hex id; use either in CLI. Backfill old tickets on first open. **`ticket reindex`** rebuilds log parser index without re-uploading.

## Config (`fault-desk.json`)
```json
"desk_ref_prefix": "FD"
```

## Commands
```bash
python3 -m fault_desk ticket create "Title" --inc INC8001 --sys-id abc
# prints: desk_ref, id, title, status

python3 -m fault_desk ticket show FD-2026-0001
python3 -m fault_desk ticket reindex FD-2026-0001

./scripts/pilot_uat.sh
```

Work notes include **Desk reference** when present.

## How to test
```bash
make test
./scripts/pilot_uat.sh
make smoke   # optional Ollama
```