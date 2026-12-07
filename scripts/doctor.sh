#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.." || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .venv/bin/activate ] && . .venv/bin/activate
exec python3 -m fault_desk doctor "$@"