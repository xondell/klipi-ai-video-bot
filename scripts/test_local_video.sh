#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  printf 'Bot environment is missing. Run ./setup_local_ai.sh first.\n' >&2
  exit 1
fi
if [[ ! -f "$ROOT/.env" ]]; then
  printf '.env is missing. Run ./setup_local_ai.sh first.\n' >&2
  exit 1
fi

exec "$ROOT/.venv/bin/python" -m app.main doctor --local-video-test
