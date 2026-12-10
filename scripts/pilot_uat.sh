#!/usr/bin/env bash
# Pilot UAT (synthetic) — no Ollama required. Run from repo root after make setup.
set -eu
cd "$(dirname "$0")/.." || exit 1
PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Run: make setup"
  exit 1
fi
export PYTHONPATH="$(pwd)"
FIXTURE="tests/fixtures/evs_ingest_fail.log"
echo "== doctor =="
"$PY" -m fault_desk doctor
echo "== create ticket with INC =="
OUT=$("$PY" -m fault_desk ticket create "Pilot UAT" --inc INC-PILOT --sys-id pilot_sys_id)
REF=$(echo "$OUT" | awk '{print $1}')
ID=$(echo "$OUT" | awk '{print $2}')
echo "desk_ref=$REF id=$ID"
echo "== attach + reindex by desk ref =="
"$PY" -m fault_desk ticket attach "$REF" "$FIXTURE" --product xt_via
"$PY" -m fault_desk ticket reindex "$REF"
echo "== show =="
"$PY" -m fault_desk ticket show "$REF"
echo "Pilot UAT script done. Optional: ticket ask with Ollama running."