#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo "ERROR: $ROOT/.env is missing. Run ./setup_local_ai.sh first." >&2
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  echo "ERROR: bot virtual environment is missing. Run ./setup_local_ai.sh first." >&2
  exit 1
fi

# Parse .env through the application's settings loader instead of sourcing secrets as shell code.
mapfile -t LOCAL_PATHS < <("$ROOT/.venv/bin/python" - <<'PY'
from app.config.settings import Settings
s=Settings()
print("true" if s.local_video_enabled else "false")
print(str(s.wangp_dir.expanduser().resolve()) if s.wangp_dir else "")
print(str(s.wangp_python.expanduser().resolve()) if s.wangp_python else "")
PY
)
LOCAL_ENABLED="${LOCAL_PATHS[0]:-false}"
WANGP_DIR_VALUE="${LOCAL_PATHS[1]:-}"
WANGP_PYTHON_VALUE="${LOCAL_PATHS[2]:-}"

if [[ "$LOCAL_ENABLED" == "true" ]]; then
  if [[ ! -f "$ROOT/.local_ai_install.json" ]]; then
    echo "ERROR: Local AI is enabled but installation state is missing. Run ./setup_local_ai.sh first." >&2
    exit 1
  fi
  mapfile -t LOCAL_STATE_DATA < <("$ROOT/.venv/bin/python" - "$ROOT/.local_ai_install.json" <<'PY'
import json,sys
try:
    d=json.load(open(sys.argv[1],encoding="utf-8"))
    print("ready" if d.get("status")=="ready" and d.get("smoke_test") is True and d.get("model_status")=="installed" else "partial")
    print(str(d.get("wangp_commit") or ""))
except Exception:
    print("partial")
    print("")
PY
)
  LOCAL_STATE="${LOCAL_STATE_DATA[0]:-partial}"
  STORED_WANGP_COMMIT="${LOCAL_STATE_DATA[1]:-}"
  if [[ "$LOCAL_STATE" != "ready" ]]; then
    echo "ERROR: Local AI installation is not validated as ready. Re-run ./setup_local_ai.sh." >&2
    exit 1
  fi
  if [[ -z "$WANGP_DIR_VALUE" || ! -f "$WANGP_DIR_VALUE/wgp.py" ]]; then
    echo "ERROR: WanGP path is not ready: ${WANGP_DIR_VALUE:-<unset>}" >&2
    echo "Run ./setup_local_ai.sh to repair the local AI installation." >&2
    exit 1
  fi
  if [[ -z "$WANGP_PYTHON_VALUE" || ! -x "$WANGP_PYTHON_VALUE" ]]; then
    echo "ERROR: WanGP Python is not ready: ${WANGP_PYTHON_VALUE:-<unset>}" >&2
    echo "Run ./setup_local_ai.sh to repair the local AI installation." >&2
    exit 1
  fi
  CURRENT_WANGP_COMMIT="$(git -C "$WANGP_DIR_VALUE" rev-parse HEAD 2>/dev/null || true)"
  if [[ -n "$STORED_WANGP_COMMIT" && -n "$CURRENT_WANGP_COMMIT" && "$STORED_WANGP_COMMIT" != "$CURRENT_WANGP_COMMIT" ]]; then
    echo "ERROR: WanGP changed since the last successful local smoke test. Run ./setup_local_ai.sh to revalidate it." >&2
    exit 1
  fi
fi

exec "$ROOT/.venv/bin/python" -m app.main run
