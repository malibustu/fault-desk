#!/usr/bin/env bash
# Usage: scripts/run.sh [setup|run|test|clean|verify-ui]
set -u
cd "$(dirname "$0")/.." || exit 1
export PYTHONPATH="$(pwd)${PYTHONPATH:+:$PYTHONPATH}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .venv/bin/activate ] && . .venv/bin/activate

do_setup() {
  if python3 -m venv .venv 2>/dev/null; then
    # shellcheck source=/dev/null
    . .venv/bin/activate
    pip install -q pytest pymupdf
  else
    echo "venv unavailable; installing pytest for current user"
    pip install -q --user pytest pymupdf
  fi
}

do_run() {
  echo "repo: $(pwd)"
  python3 -m fault_desk desk --host 127.0.0.1 --port 8780
}

do_verify_ui() {
  echo "repo: $(pwd)"
  python3 -m fault_desk desk --print-ui-build
}

do_test() {
  python3 -m pytest tests -q
}

do_clean() {
  rm -rf .pytest_cache tests/.test_workspace outputs
  echo "Removed pytest cache and test workspaces (not data/)."
}

cmd="${1:-run}"
case "$cmd" in
  verify-ui) do_verify_ui ;;
  *) "do_$cmd" ;;
esac
status=$?
exit "$status"