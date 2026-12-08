#!/usr/bin/env bash
# End-to-end smoke (synthetic data). Uses venv python. Needs Ollama + valid ollama_model.
set -eu
cd "$(dirname "$0")/.." || exit 1
PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Run: make setup"
  exit 1
fi
export PYTHONPATH="$(pwd)"
LOG=/tmp/fault-desk-smoke.log
PDF=/tmp/fault-desk-smoke.pdf
cat >"$LOG" <<'EOF'
2026-01-01T11:59:50Z job 99999 SYNTHETIC_TEST ingest pipeline start
2026-01-01T12:00:00Z job 99999 SYNTHETIC_TEST failure on ingest
2026-01-01T12:00:01Z job 99999 ERROR_CODE=INGEST_TEST destination unreachable
EOF
"$PY" << 'PY'
import pymupdf
p = pymupdf.open()
pg = p.new_page()
pg.insert_text((72, 72), "SYNTHETIC_TEST codec listed on page 1.")
p.save("/tmp/fault-desk-smoke.pdf")
p.close()
PY
"$PY" -m fault_desk doctor
TICKET=$("$PY" -m fault_desk ticket create "Smoke test" | awk '{print $1}')
"$PY" -m fault_desk ticket attach "$TICKET" "$LOG" --product xt_via
"$PY" -m fault_desk manual import "$PDF" --product xt_via --title "Smoke manual"
echo "ticket=$TICKET"
"$PY" -m fault_desk ticket ask "$TICKET" "What happened to job 99999 and SYNTHETIC_TEST?"