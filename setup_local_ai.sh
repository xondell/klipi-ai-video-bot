#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

STATE_DIR="$ROOT/.local_ai"
STATE_FILE="$ROOT/.local_ai_install.json"
BENCHMARK_FILE="$ROOT/local_ai_benchmark.json"
ENV_FILE="$ROOT/.env"
ENV_EXAMPLE="$ROOT/.env.example"
LOG_FILE="$STATE_DIR/setup.log"
OFFICIAL_WANGP_REPO="https://github.com/deepbeepmeep/Wan2GP.git"
DEFAULT_WANGP_DIR="$HOME/AI/WanGP"
DEFAULT_MODEL_CACHE="$HOME/AI/models"
MIN_FREE_FALLBACK_GIB=25
SAFETY_RESERVE_GIB=20
INSTALL_STATUS="partial"
SMOKE_PASSED=false
MODEL_READY=false
I2V_READY=false
LOW_MEMORY_FALLBACK=false
RUNTIME_FRAMES=49
RUNTIME_STEPS=20

mkdir -p "$STATE_DIR"
: > "$LOG_FILE"

log() { printf '%s\n' "$*" | tee -a "$LOG_FILE"; }
warn() { printf '⚠️  %s\n' "$*" | tee -a "$LOG_FILE" >&2; }
die() { printf 'ERROR: %s\n' "$*" | tee -a "$LOG_FILE" >&2; write_state "partial" false || true; exit 1; }

on_error() {
  local rc=$? line=${BASH_LINENO[0]:-?}
  printf '\nERROR: setup_local_ai.sh failed at line %s (exit %s).\nSee: %s\n' "$line" "$rc" "$LOG_FILE" >&2
  write_state "partial" false >/dev/null 2>&1 || true
  exit "$rc"
}
trap on_error ERR

prompt_yes_default() {
  local prompt=$1 answer
  read -r -p "$prompt [Y/n] " answer || true
  [[ -z "$answer" || "$answer" =~ ^[Yy]$ ]]
}

prompt_no_default() {
  local prompt=$1 answer
  read -r -p "$prompt [y/N] " answer || true
  [[ "$answer" =~ ^[Yy]$ ]]
}

expand_path() {
  local raw=$1
  raw="${raw/#\~/$HOME}"
  realpath -m -- "$raw"
}

env_get() {
  local key=$1
  [[ -f "$ENV_FILE" ]] || return 0
  python3 - "$ENV_FILE" "$key" <<'PY'
import sys
path,key=sys.argv[1:]
value=""
for raw in open(path,encoding="utf-8",errors="ignore"):
    line=raw.strip()
    if not line or line.startswith("#") or "=" not in line: continue
    k,v=line.split("=",1)
    if k.strip()==key:
        v=v.strip()
        if len(v)>=2 and v[0]==v[-1] and v[0] in "\"'": v=v[1:-1]
        value=v
print(value)
PY
}

env_set() {
  local key=$1 value=$2
  python3 - "$ENV_FILE" "$key" "$value" <<'PY'
import json,sys
path,key,value=sys.argv[1:]
try:
    lines=open(path,encoding="utf-8").read().splitlines()
except FileNotFoundError:
    lines=[]
encoded=json.dumps(value,ensure_ascii=False)
out=[]; replaced=False
for line in lines:
    if line.lstrip().startswith("#") or "=" not in line:
        out.append(line); continue
    k=line.split("=",1)[0].strip()
    if k==key:
        if not replaced: out.append(f"{key}={encoded}"); replaced=True
    else:
        out.append(line)
if not replaced:
    if out and out[-1] != "": out.append("")
    out.append(f"{key}={encoded}")
open(path,"w",encoding="utf-8").write("\n".join(out)+"\n")
PY
}

write_state() {
  local status=${1:-partial} smoke=${2:-false}
  local commit="" pyver="" torchver="" torchcuda=""
  if [[ -n "${WANGP_DIR:-}" && -d "${WANGP_DIR:-}/.git" ]]; then
    commit="$(git -C "$WANGP_DIR" rev-parse HEAD 2>/dev/null || true)"
  fi
  if [[ -n "${WANGP_PYTHON:-}" && -x "${WANGP_PYTHON:-}" ]]; then
    pyver="$($WANGP_PYTHON -c 'import sys;print(sys.version.split()[0])' 2>/dev/null || true)"
    read -r torchver torchcuda < <("$WANGP_PYTHON" - <<'PY' 2>/dev/null || true
try:
 import torch
 print(torch.__version__, torch.version.cuda or "unknown")
except Exception:
 print("unknown unknown")
PY
)
  fi
  STATUS="$status" SMOKE="$smoke" COMMIT="$commit" PYVER="$pyver" TORCHVER="$torchver" TORCHCUDA="$torchcuda" \
  GPU_NAME="${GPU_NAME:-unknown}" VRAM_MB="${VRAM_MB:-0}" WANGP_DIR_VALUE="${WANGP_DIR:-}" \
  WANGP_PYTHON_VALUE="${WANGP_PYTHON:-}" MODEL_READY_VALUE="$MODEL_READY" I2V_READY_VALUE="$I2V_READY" \
  LOW_MEM_VALUE="$LOW_MEMORY_FALLBACK" python3 - "$STATE_FILE" <<'PY'
import json,os,sys,datetime
p=sys.argv[1]
def b(name): return os.environ.get(name,"false").lower()=="true"
data={
 "backend":"wangp",
 "model":"wan21_t2v_1_3b",
 "wangp_model_type":"t2v_1.3B",
 "gpu":os.environ.get("GPU_NAME","unknown"),
 "vram_mb":int(float(os.environ.get("VRAM_MB","0") or 0)),
 "wangp_dir":os.environ.get("WANGP_DIR_VALUE",""),
 "wangp_python":os.environ.get("WANGP_PYTHON_VALUE",""),
 "wangp_commit":os.environ.get("COMMIT",""),
 "python_version":os.environ.get("PYVER",""),
 "pytorch_version":os.environ.get("TORCHVER",""),
 "torch_cuda_runtime":os.environ.get("TORCHCUDA",""),
 "model_status":"installed" if b("MODEL_READY_VALUE") else "not_ready",
 "optional_i2v":b("I2V_READY_VALUE"),
 "low_memory_fallback":b("LOW_MEM_VALUE"),
 "status":os.environ.get("STATUS","partial"),
 "smoke_test":b("SMOKE"),
 "updated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
open(p,"w",encoding="utf-8").write(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
PY
}

human_gib() {
  python3 - "$1" <<'PY'
import sys
n=int(float(sys.argv[1] or 0))
print(f"{n/1024**3:.1f} GB")
PY
}

content_length() {
  local url=$1
  curl -fsSIL --retry 2 --retry-delay 2 "$url" 2>/dev/null | awk '{k=tolower($1); if(k=="x-linked-size:"){gsub("\\r","",$2); v=$2} if(k=="content-length:"){gsub("\\r","",$2); if($2+0>v+0) v=$2}} END{print v+0}'
}


run_wangp() {
  local settings_json=$1 output_dir=$2 run_log=$3 lowmem=${4:-false}
  mkdir -p "$output_dir" "$(dirname "$run_log")"
  local profile="4"
  [[ "$lowmem" == "true" ]] && profile="4.5"
  local cmd=("$WANGP_PYTHON" "$WANGP_DIR/wgp.py" --process "$settings_json" --output-dir "$output_dir" --verbose 1 --profile "$profile" --attention sdpa)
  if [[ "$lowmem" == "true" ]]; then
    cmd+=(--fp16 --perc-reserved-mem-max 0.2)
  fi
  log "WanGP command: python wgp.py --process $(basename "$settings_json") --output-dir $output_dir --profile $profile --attention sdpa$([[ "$lowmem" == true ]] && printf ' --fp16 --perc-reserved-mem-max 0.2')"
  set +e
  (cd "$WANGP_DIR" && HF_HOME="$MODEL_CACHE_DIR" HUGGINGFACE_HUB_CACHE="$MODEL_CACHE_DIR/hub" PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True" \
    "${cmd[@]}") 2>&1 | tee "$run_log"
  local rc=${PIPESTATUS[0]}
  set -e
  return "$rc"
}

run_wangp_monitored() {
  local settings_json=$1 output_dir=$2 run_log=$3 peak_file=$4 lowmem=${5:-false}
  mkdir -p "$output_dir" "$(dirname "$run_log")"
  local profile="4"
  [[ "$lowmem" == "true" ]] && profile="4.5"
  local cmd=("$WANGP_PYTHON" "$WANGP_DIR/wgp.py" --process "$settings_json" --output-dir "$output_dir" --verbose 1 --profile "$profile" --attention sdpa)
  if [[ "$lowmem" == "true" ]]; then cmd+=(--fp16 --perc-reserved-mem-max 0.2); fi
  : > "$peak_file"
  set +e
  (
    cd "$WANGP_DIR"
    HF_HOME="$MODEL_CACHE_DIR" HUGGINGFACE_HUB_CACHE="$MODEL_CACHE_DIR/hub" PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True" \
      "${cmd[@]}"
  ) > >(tee "$run_log") 2>&1 &
  local pid=$! peak=0 used=0
  while kill -0 "$pid" 2>/dev/null; do
    used="$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -dc '0-9' || true)"
    [[ -n "$used" && "$used" -gt "$peak" ]] && peak=$used
    sleep 2
  done
  wait "$pid"; local rc=$?
  set -e
  printf '%s\n' "$peak" > "$peak_file"
  return "$rc"
}

latest_mp4() {
  find "$1" -type f -name '*.mp4' -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n1 | cut -d' ' -f2-
}

create_settings_json() {
  local path=$1 model_type=$2 frames=$3 steps=$4 prompt=$5 image_start=${6:-}
  MODEL_TYPE="$model_type" FRAMES="$frames" STEPS="$steps" PROMPT="$prompt" IMAGE_START="$image_start" python3 - "$path" <<'PY'
import json,os,sys
p={
 "model_type":os.environ["MODEL_TYPE"],
 "prompt":os.environ["PROMPT"],
 "resolution":"832x480",
 "video_length":int(os.environ["FRAMES"]),
 "num_inference_steps":int(os.environ["STEPS"]),
 "seed":-1,
}
if os.environ.get("IMAGE_START"): p["image_start"]=os.environ["IMAGE_START"]
open(sys.argv[1],"w",encoding="utf-8").write(json.dumps(p,indent=2,ensure_ascii=False)+"\n")
PY
}

printf '%s\n' '========================================' ' AI MUSIC VIDEO — LOCAL AI INSTALLER' '========================================' ''
printf 'Bot project root ........ %s\n' "$ROOT"
printf 'Existing .env ........... %s\n' "$([[ -f "$ENV_FILE" ]] && printf found || printf not-found)"
printf 'Bot environment ......... %s\n' "$([[ -x "$ROOT/.venv/bin/python" ]] && printf found || printf not-found)"
printf 'Database ................ %s\n\n' "$([[ -f "$ROOT/data/app.db" ]] && printf found || printf will-be-created)"

# --- hardware detection ---
[[ "$(uname -s)" == "Linux" ]] || die "This installer is for Ubuntu Linux."
if [[ -f /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  OS_NAME="${PRETTY_NAME:-${NAME:-Linux}}"
else
  OS_NAME="$(uname -sr)"
fi
command -v nvidia-smi >/dev/null 2>&1 || die "nvidia-smi was not found. This installer requires the existing NVIDIA driver; it will not replace your driver."
GPU_ROW="$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits | head -n1)"
IFS=',' read -r GPU_NAME VRAM_MB DRIVER_VERSION <<< "$GPU_ROW"
GPU_NAME="$(echo "$GPU_NAME" | xargs)"; VRAM_MB="$(echo "$VRAM_MB" | xargs | cut -d. -f1)"; DRIVER_VERSION="$(echo "$DRIVER_VERSION" | xargs)"
CUDA_SUPPORT="$(nvidia-smi | sed -n 's/.*CUDA Version: *\([0-9.]*\).*/\1/p' | head -n1)"
RAM_MB="$(free -m | awk '/^Mem:/ {print $2}')"; SWAP_MB="$(free -m | awk '/^Swap:/ {print $2}')"
DISK_FREE_HUMAN="$(df -h "$HOME" | awk 'NR==2 {print $4}')"

printf 'Detected system:\n\n'
printf 'OS .............. %s\n' "$OS_NAME"
printf 'GPU ............. %s\n' "$GPU_NAME"
printf 'VRAM ............ %s MiB\n' "$VRAM_MB"
printf 'RAM ............. %.1f GiB\n' "$(awk -v m="$RAM_MB" 'BEGIN{printf "%.1f",m/1024}')"
printf 'Swap ............ %.1f GiB\n' "$(awk -v m="$SWAP_MB" 'BEGIN{printf "%.1f",m/1024}')"
printf 'Driver .......... %s\n' "$DRIVER_VERSION"
printf 'CUDA support .... %s\n' "${CUDA_SUPPORT:-unknown}"
printf 'Disk free ....... %s\n\n' "$DISK_FREE_HUMAN"
printf '%s\n\n' 'Recommended backend:' 'WanGP' 'Wan 2.1 T2V 1.3B' '832x480 (480p)' 'Low-VRAM profile 4 / SDPA'

if (( VRAM_MB >= 6000 )); then
  log "✅ GPU supported for Wan 1.3B low-VRAM mode"
else
  warn "Less than the recommended 6 GB VRAM was detected (${VRAM_MB} MiB)."
  prompt_no_default "Continue anyway?" || die "Stopped before AI installation because VRAM is below the recommended minimum."
fi
prompt_yes_default "Continue?" || { log "Cancelled by user."; exit 0; }

read -r -p "WanGP installation directory: [$DEFAULT_WANGP_DIR] " WANGP_INPUT || true
WANGP_DIR="$(expand_path "${WANGP_INPUT:-$DEFAULT_WANGP_DIR}")"
read -r -p "AI model/cache directory: [$DEFAULT_MODEL_CACHE] " CACHE_INPUT || true
MODEL_CACHE_DIR="$(expand_path "${CACHE_INPUT:-$DEFAULT_MODEL_CACHE}")"

printf '\nLocal AI models\n\n[1] Wan 2.1 T2V 1.3B\n    Recommended / required / 6 GB VRAM target\n\n[2] Wan Fun InP Image-to-Video 1.3B\n    Optional\n\n'
if prompt_no_default "Install optional Image-to-Video model too?"; then INSTALL_I2V=true; else INSTALL_I2V=false; fi
if prompt_yes_default "Make Local Wan the default video generator?"; then MAKE_LOCAL_DEFAULT=true; else MAKE_LOCAL_DEFAULT=false; fi

# --- system packages ---
NEEDED_PKGS=()
for pair in "git:git" "curl:curl" "wget:wget" "ffmpeg:ffmpeg" "python3:python3"; do
  cmd=${pair%%:*}; pkg=${pair##*:}; command -v "$cmd" >/dev/null 2>&1 || NEEDED_PKGS+=("$pkg")
done
if ! command -v make >/dev/null 2>&1 || ! command -v gcc >/dev/null 2>&1; then NEEDED_PKGS+=("build-essential"); fi
if command -v dpkg-query >/dev/null 2>&1; then
  dpkg-query -W -f='${Status}' python3-venv 2>/dev/null | grep -q 'install ok installed' || NEEDED_PKGS+=("python3-venv")
elif command -v python3 >/dev/null 2>&1; then
  python3 -m venv --help >/dev/null 2>&1 || NEEDED_PKGS+=("python3-venv")
else
  NEEDED_PKGS+=("python3-venv")
fi
if ((${#NEEDED_PKGS[@]})); then
  printf '\nSystem packages need to be installed. Ubuntu may ask for your password.\nPackages: %s\n\n' "${NEEDED_PKGS[*]}"
  sudo apt update
  sudo apt install -y ca-certificates "${NEEDED_PKGS[@]}"
else
  log "✅ Required Ubuntu system packages already present"
fi

mkdir -p "$(dirname "$WANGP_DIR")" "$MODEL_CACHE_DIR"

ensure_wangp_local_excludes() {
  [[ -d "$WANGP_DIR/.git" ]] || return 0
  local exclude="$WANGP_DIR/.git/info/exclude" pattern
  mkdir -p "$(dirname "$exclude")"; touch "$exclude"
  # These are machine-local artifacts created by WanGP's own installer. Keeping
  # them out of git status lets later runs distinguish real source edits from
  # an installed environment without modifying WanGP's tracked .gitignore.
  for pattern in "env_conda/" "envs.json" "SageAttention/"; do
    grep -Fxq "$pattern" "$exclude" 2>/dev/null || printf '%s\n' "$pattern" >> "$exclude"
  done
}

# --- safe clone/update before large model/runtime downloads ---
if [[ ! -e "$WANGP_DIR" ]]; then
  log "Cloning official WanGP repository..."
  git clone "$OFFICIAL_WANGP_REPO" "$WANGP_DIR"
  ensure_wangp_local_excludes
elif [[ -d "$WANGP_DIR/.git" ]]; then
  ensure_wangp_local_excludes
  ORIGIN="$(git -C "$WANGP_DIR" remote get-url origin 2>/dev/null || true)"
  case "$ORIGIN" in
    https://github.com/deepbeepmeep/Wan2GP.git|https://github.com/deepbeepmeep/Wan2GP|git@github.com:deepbeepmeep/Wan2GP.git) ;;
    *) die "Existing repository at $WANGP_DIR has a different origin: $ORIGIN" ;;
  esac
  if [[ -n "$(git -C "$WANGP_DIR" status --porcelain)" ]]; then
    warn "Existing WanGP checkout has local changes. It will NOT be reset or overwritten; update is skipped."
  else
    log "Updating existing WanGP safely (fast-forward only)..."
    git -C "$WANGP_DIR" pull --ff-only
  fi
else
  die "$WANGP_DIR already exists but is not a Git repository. Nothing was deleted. Choose another directory or move it yourself."
fi
WANGP_COMMIT="$(git -C "$WANGP_DIR" rev-parse HEAD)"
log "WanGP commit: $WANGP_COMMIT"

# --- disk budget before large downloads ---
MODEL_DEF_LOCAL="$WANGP_DIR/defaults/t2v_1.3B.json"
I2V_DEF_LOCAL="$WANGP_DIR/defaults/fun_inp_1.3B.json"
[[ -f "$MODEL_DEF_LOCAL" ]] || die "Current WanGP checkout does not contain defaults/t2v_1.3B.json"
MODEL_URL="$(python3 - "$MODEL_DEF_LOCAL" <<'PYMODEL'
import json,sys
d=json.load(open(sys.argv[1],encoding="utf-8")); print((d.get("model") or {}).get("URLs",[""])[0])
PYMODEL
)"
MODEL_BYTES=0; [[ -n "$MODEL_URL" ]] && MODEL_BYTES="$(content_length "$MODEL_URL" || echo 0)"
I2V_BYTES=0
if [[ "$INSTALL_I2V" == true ]]; then
  [[ -f "$I2V_DEF_LOCAL" ]] || die "Current WanGP checkout does not contain defaults/fun_inp_1.3B.json"
  I2V_URL="$(python3 - "$I2V_DEF_LOCAL" <<'PYMODEL'
import json,sys
d=json.load(open(sys.argv[1],encoding="utf-8")); print((d.get("model") or {}).get("URLs",[""])[0])
PYMODEL
)"
  [[ -n "$I2V_URL" ]] && I2V_BYTES="$(content_length "$I2V_URL" || echo 0)"
fi
FREE_BYTES="$(df -PB1 "$(dirname "$WANGP_DIR")" | awk 'NR==2 {print $4}')"
RESERVE_BYTES=$((SAFETY_RESERVE_GIB * 1024 * 1024 * 1024))
FALLBACK_BYTES=$((MIN_FREE_FALLBACK_GIB * 1024 * 1024 * 1024))
REQUIRED_BYTES=$((MODEL_BYTES + I2V_BYTES + RESERVE_BYTES))
(( REQUIRED_BYTES < FALLBACK_BYTES )) && REQUIRED_BYTES=$FALLBACK_BYTES
printf '\nDisk check before PyTorch/model downloads:\n'
if (( MODEL_BYTES > 0 )); then printf 'Primary Wan weight reported by source: %s\n' "$(human_gib "$MODEL_BYTES")"; else printf 'Primary Wan weight size: source did not expose a reliable Content-Length\n'; fi
if (( I2V_BYTES > 0 )); then printf 'Optional I2V weight reported by source: %s\n' "$(human_gib "$I2V_BYTES")"; fi
printf 'Installer working reserve (runtime/shared assets/cache/outputs): %s GiB\n' "$SAFETY_RESERVE_GIB"
printf 'Required free-space safety budget: %s\n' "$(human_gib "$REQUIRED_BYTES")"
printf 'Available: %s\n\n' "$(human_gib "$FREE_BYTES")"
(( FREE_BYTES >= REQUIRED_BYTES )) || die "Not enough free disk space. Large downloads were not started."

# --- isolated WanGP runtime via the CURRENT official setup utility ---
# WanGP's official setup.py supports --env conda --auto and selects the current
# hardware-specific Python/PyTorch/kernel matrix from setup_config.json.  We call
# it only for a pristine install because its own auto-install intentionally
# recreates an already-registered environment.  Re-runs reuse the active env.
if command -v conda >/dev/null 2>&1; then
  CONDA_EXE="$(command -v conda)"
else
  MINICONDA_DIR="$HOME/.local/wangp-miniconda"
  CONDA_EXE="$MINICONDA_DIR/bin/conda"
  if [[ ! -x "$CONDA_EXE" ]]; then
    log "Installing an isolated Miniconda bootstrap required by WanGP's official installer..."
    TMP_CONDA="$(mktemp --suffix=.sh)"
    curl -fL --retry 3 -o "$TMP_CONDA" "https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh"
    bash "$TMP_CONDA" -b -p "$MINICONDA_DIR"
    rm -f "$TMP_CONDA"
    "$CONDA_EXE" config --set auto_activate_base false >/dev/null 2>&1 || true
  fi
fi
export PATH="$(dirname "$CONDA_EXE"):$PATH"
# Newer Miniconda releases may require explicit ToS acceptance before creating an env.
# This mirrors WanGP's own current Linux installer behavior and is harmless on older conda.
"$CONDA_EXE" tos accept --override-channels --channel https://repo.anaconda.com/pkgs/main >/dev/null 2>&1 || true
"$CONDA_EXE" tos accept --override-channels --channel https://repo.anaconda.com/pkgs/r >/dev/null 2>&1 || true

resolve_official_env_python() {
  python3 - "$WANGP_DIR" <<'PYENV'
import json, os, sys
root=os.path.realpath(sys.argv[1])
path=os.path.join(root,"envs.json")
try:
    d=json.load(open(path,encoding="utf-8"))
    active=d.get("active")
    item=(d.get("envs") or {}).get(active) if active else None
    if not item: raise ValueError("no active env")
    ep=item.get("path") or ""
    if not os.path.isabs(ep): ep=os.path.realpath(os.path.join(root,ep))
    py=os.path.join(ep,"bin","python")
    print(py if os.path.isfile(py) and os.access(py,os.X_OK) else "")
except Exception:
    print("")
PYENV
}

WANGP_PYTHON="$(resolve_official_env_python)"
OFFICIAL_ENV_DIR="$WANGP_DIR/env_conda"
if [[ -n "$WANGP_PYTHON" ]]; then
  log "✅ Reusing WanGP environment registered by its official setup utility: $WANGP_PYTHON"
elif [[ -d "$OFFICIAL_ENV_DIR" ]]; then
  # A directory exists but is not registered. Never let setup.py --auto delete it.
  if [[ -x "$OFFICIAL_ENV_DIR/bin/python" ]]; then
    WANGP_PYTHON="$OFFICIAL_ENV_DIR/bin/python"
    warn "Found an unregistered WanGP env_conda. It is preserved and reused; official auto-install is not rerun destructively."
  else
    die "$OFFICIAL_ENV_DIR exists but is not a usable registered WanGP environment. It was NOT deleted."
  fi
else
  log "Installing WanGP through the repository's current official setup.py --env conda --auto flow..."
  OFFICIAL_INSTALL_LOG="$STATE_DIR/wangp_official_install.log"
  # Keep the global ERR trap from aborting on optional accelerator failures
  # inside WanGP's own auto-installer. The official RTX_30 profile currently
  # attempts extras such as SpargeAttn; our bot runtime intentionally uses
  # SDPA, so a failed optional accelerator must not discard an otherwise
  # usable Torch/WanGP environment. Commands used as an `if` condition are
  # exempt from Bash ERR-trap propagation even with `set -E -o pipefail`.
  if (cd "$WANGP_DIR" && python3 setup.py install --env conda --auto) 2>&1 | tee "$OFFICIAL_INSTALL_LOG"; then
    OFFICIAL_INSTALL_RC=0
  else
    OFFICIAL_INSTALL_RC=$?
  fi
  WANGP_PYTHON="$(resolve_official_env_python)"
  if [[ -z "$WANGP_PYTHON" && -x "$OFFICIAL_ENV_DIR/bin/python" ]]; then
    WANGP_PYTHON="$OFFICIAL_ENV_DIR/bin/python"
  fi
  [[ -n "$WANGP_PYTHON" ]] || die "WanGP's official installer did not create a usable environment. See $OFFICIAL_INSTALL_LOG"
  if (( OFFICIAL_INSTALL_RC != 0 )); then
    warn "WanGP's official installer reported an optional accelerator/setup error. Core runtime will be verified and repaired without deleting the environment."
  else
    log "✅ WanGP official installer completed"
  fi
fi

# Verify/repair only the core runtime in-place.  This is intentionally non-destructive
# and uses the exact Torch command published by the checked-out WanGP setup matrix.
WANGP_TORCH_CMD="$(python3 - "$WANGP_DIR/setup_config.json" <<'PYCFG'
import json,sys
try: print(json.load(open(sys.argv[1],encoding="utf-8"))["components"]["torch"]["cu130"]["cmd"])
except Exception: print("torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu130")
PYCFG
)"
RUNTIME_FINGERPRINT="$(cat "$WANGP_DIR/setup_config.json" "$WANGP_DIR/requirements.txt" | sha256sum | awk '{print $1}')"
WANGP_ENV="$(dirname "$(dirname "$WANGP_PYTHON")")"
RUNTIME_MARKER="$WANGP_ENV/.music_video_bot_runtime_${RUNTIME_FINGERPRINT}.ok"
RUNTIME_REUSED=false
if [[ -f "$RUNTIME_MARKER" ]] && "$WANGP_PYTHON" -c 'import torch,mmgp,gradio,transformers' >/dev/null 2>&1; then
  RUNTIME_REUSED=true
  log "✅ WanGP Python/PyTorch dependencies already match this checkout; skipping reinstall"
else
  if ! "$WANGP_PYTHON" -c 'import torch,mmgp' >/dev/null 2>&1; then
    log "Verifying/repairing WanGP core dependencies in-place..."
    read -r -a TORCH_ARGS <<< "$WANGP_TORCH_CMD"
    "$WANGP_PYTHON" -m pip install --upgrade pip setuptools wheel
    "$WANGP_PYTHON" -m pip install "${TORCH_ARGS[@]}"
    "$WANGP_PYTHON" -m pip install -r "$WANGP_DIR/requirements.txt"
  else
    # Source changed but runtime still imports. Refresh requirements without replacing the env.
    log "WanGP checkout changed; refreshing requirements in the existing environment..."
    "$WANGP_PYTHON" -m pip install -r "$WANGP_DIR/requirements.txt"
  fi
  rm -f "$WANGP_ENV"/.music_video_bot_runtime_*.ok 2>/dev/null || true
  touch "$RUNTIME_MARKER"
fi
log "Existing NVIDIA driver is preserved. No system CUDA Toolkit will be installed; the isolated PyTorch CUDA runtime is validated below."

# --- CUDA smoke test (driver stays untouched) ---
printf '\nChecking CUDA...\n\n'
set +e
CUDA_JSON="$($WANGP_PYTHON - <<'PY'
import json,torch
print(json.dumps({
 "torch":torch.__version__,
 "torch_cuda":torch.version.cuda,
 "available":torch.cuda.is_available(),
 "gpu":torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
 "vram":int(torch.cuda.get_device_properties(0).total_memory/1024/1024) if torch.cuda.is_available() else 0,
}))
PY
)"; CUDA_RC=$?
set -e
(( CUDA_RC == 0 )) || die "PyTorch could not start in the isolated WanGP environment. Existing NVIDIA driver was not modified."
CUDA_AVAILABLE="$(python3 -c 'import json,sys;print(str(json.loads(sys.argv[1])["available"]).lower())' "$CUDA_JSON")"
TORCH_VERSION="$(python3 -c 'import json,sys;print(json.loads(sys.argv[1])["torch"])' "$CUDA_JSON")"
TORCH_CUDA="$(python3 -c 'import json,sys;print(json.loads(sys.argv[1])["torch_cuda"])' "$CUDA_JSON")"
TORCH_GPU="$(python3 -c 'import json,sys;print(json.loads(sys.argv[1])["gpu"])' "$CUDA_JSON")"
TORCH_VRAM="$(python3 -c 'import json,sys;print(json.loads(sys.argv[1])["vram"])' "$CUDA_JSON")"
printf 'PyTorch ............ %s\n' "$TORCH_VERSION"
printf 'CUDA available ...... %s\n' "$([[ "$CUDA_AVAILABLE" == true ]] && printf YES || printf NO)"
printf 'Torch CUDA runtime .. %s\n' "$TORCH_CUDA"
printf 'GPU ................ %s\n' "$TORCH_GPU"
printf 'VRAM ............... %s MiB\n' "$TORCH_VRAM"
[[ "$CUDA_AVAILABLE" == true ]] || die "torch.cuda.is_available() is false. The installer will not replace your NVIDIA driver automatically."

# --- model initialization / automatic download through WanGP itself ---
PREFETCH_JSON="$STATE_DIR/prefetch_t2v_1_3b.json"
PREFETCH_OUT="$STATE_DIR/prefetch_output"
PREFETCH_LOG="$STATE_DIR/prefetch.log"
create_settings_json "$PREFETCH_JSON" "t2v_1.3B" 25 1 "A calm cinematic shot of clouds moving over mountains at sunrise, slow camera movement."
MODEL_ARCH="$(python3 - "$MODEL_DEF_LOCAL" <<'PYMODEL'
import json,sys
d=json.load(open(sys.argv[1],encoding="utf-8")); print((d.get("model") or {}).get("architecture", ""))
PYMODEL
)"
[[ "$MODEL_ARCH" == "t2v_1.3B" ]] || die "WanGP model registry does not identify the required t2v_1.3B architecture."
DRY_LOG="$STATE_DIR/wangp_dry_run.log"
mkdir -p "$PREFETCH_OUT"
run_dry_check() {
  set +e
  (cd "$WANGP_DIR" && HF_HOME="$MODEL_CACHE_DIR" HUGGINGFACE_HUB_CACHE="$MODEL_CACHE_DIR/hub" "$WANGP_PYTHON" "$WANGP_DIR/wgp.py" \
    --process "$PREFETCH_JSON" --output-dir "$PREFETCH_OUT" --verbose 1 --profile 4 --attention sdpa --dry-run) >"$DRY_LOG" 2>&1
  local rc=$?
  set -e
  return "$rc"
}
if ! run_dry_check; then
  if [[ "$RUNTIME_REUSED" == true ]]; then
    warn "WanGP dry-run detected a damaged/missing runtime component; repairing requirements in-place once."
    "$WANGP_PYTHON" -m pip install -r "$WANGP_DIR/requirements.txt"
    touch "$RUNTIME_MARKER"
    run_dry_check || die "WanGP headless CLI/settings dry-run still fails after runtime repair. See $DRY_LOG"
  else
    die "WanGP headless CLI/settings dry-run failed. See $DRY_LOG"
  fi
fi
log "✅ WanGP headless CLI and t2v_1.3B model registry validated"
PREVIOUS_MODEL_READY="$(CURRENT_WANGP_DIR="$WANGP_DIR" CURRENT_WANGP_COMMIT="$WANGP_COMMIT" python3 - "$STATE_FILE" <<'PY' 2>/dev/null || true
import json,os,sys
try:
 d=json.load(open(sys.argv[1])); print(str(
   d.get("model_status")=="installed"
   and d.get("wangp_dir")==os.environ["CURRENT_WANGP_DIR"]
   and d.get("wangp_commit")==os.environ["CURRENT_WANGP_COMMIT"]
 ).lower())
except Exception: print("false")
PY
)"
MODEL_BASENAME="${MODEL_URL##*/}"
if [[ -n "$MODEL_BASENAME" ]] && find "$WANGP_DIR" "$MODEL_CACHE_DIR" -type f -name "$MODEL_BASENAME" -size +100M -print -quit 2>/dev/null | grep -q .; then PREVIOUS_MODEL_READY=true; fi
if [[ "$PREVIOUS_MODEL_READY" == true ]]; then
  log "✅ Wan 2.1 T2V 1.3B already initialized for this WanGP checkout; preserving cached files"
  MODEL_READY=true
else
  rm -rf "$PREFETCH_OUT"; mkdir -p "$PREFETCH_OUT"
  printf '\nDownloading Local Wan video model...\n\nModel:\nWan 2.1 T2V 1.3B\n\nWanGP will use its own official model definition and download mechanism.\nThis may download several GB and is resumable according to the underlying HTTP/cache mechanism.\n\n'
  if run_wangp "$PREFETCH_JSON" "$PREFETCH_OUT" "$PREFETCH_LOG" false && [[ -n "$(latest_mp4 "$PREFETCH_OUT")" ]]; then
    MODEL_READY=true
  elif grep -Eqi 'out of memory|CUDA.*OOM' "$PREFETCH_LOG"; then
    warn "CUDA OOM during model initialization; retrying with WanGP's documented minimum-memory flags."
    rm -rf "$PREFETCH_OUT"; mkdir -p "$PREFETCH_OUT"
    if run_wangp "$PREFETCH_JSON" "$PREFETCH_OUT" "$PREFETCH_LOG" true && [[ -n "$(latest_mp4 "$PREFETCH_OUT")" ]]; then
      MODEL_READY=true; LOW_MEMORY_FALLBACK=true
    else
      die "Wan 2.1 1.3B initialization failed even with the low-memory fallback. See $PREFETCH_LOG"
    fi
  else
    die "Wan 2.1 1.3B initialization/model download failed. See $PREFETCH_LOG"
  fi
fi
[[ "$MODEL_READY" == true ]] && log "✅ Model downloaded/initialized through WanGP"

# --- optional low-VRAM I2V model ---
EXISTING_I2V_STATE="$(CURRENT_WANGP_DIR="$WANGP_DIR" CURRENT_WANGP_COMMIT="$WANGP_COMMIT" python3 - "$STATE_FILE" <<'PY' 2>/dev/null || true
import json,os,sys
try:
 d=json.load(open(sys.argv[1])); print(str(
   bool(d.get("optional_i2v"))
   and d.get("wangp_dir")==os.environ["CURRENT_WANGP_DIR"]
   and d.get("wangp_commit")==os.environ["CURRENT_WANGP_COMMIT"]
 ).lower())
except Exception: print("false")
PY
)"
[[ "$EXISTING_I2V_STATE" == true ]] && I2V_READY=true
if [[ "$INSTALL_I2V" == true ]]; then
  PREVIOUS_I2V_READY="$EXISTING_I2V_STATE"
  I2V_BASENAME="${I2V_URL##*/}"
  if [[ -n "$I2V_BASENAME" ]] && find "$WANGP_DIR" "$MODEL_CACHE_DIR" -type f -name "$I2V_BASENAME" -size +100M -print -quit 2>/dev/null | grep -q .; then PREVIOUS_I2V_READY=true; fi
  if [[ "$PREVIOUS_I2V_READY" == true ]]; then
    I2V_READY=true
    log "✅ Optional Local Image→Video model already initialized; preserving cached files"
  else
    I2V_IMAGE="$STATE_DIR/i2v_reference.png"
    ffmpeg -y -f lavfi -i "color=c=skyblue:s=832x480" -frames:v 1 "$I2V_IMAGE" >/dev/null 2>&1
    I2V_JSON="$STATE_DIR/prefetch_i2v_1_3b.json"; I2V_OUT="$STATE_DIR/i2v_prefetch_output"; I2V_LOG="$STATE_DIR/i2v_prefetch.log"
    rm -rf "$I2V_OUT"; mkdir -p "$I2V_OUT"
    create_settings_json "$I2V_JSON" "fun_inp_1.3B" 25 1 "A subtle cinematic camera movement through this scene." "$I2V_IMAGE"
    log "Installing optional Wan Fun InP Image-to-Video 1.3B through WanGP..."
    if run_wangp "$I2V_JSON" "$I2V_OUT" "$I2V_LOG" "$LOW_MEMORY_FALLBACK" && [[ -n "$(latest_mp4 "$I2V_OUT")" ]]; then
      I2V_READY=true; log "✅ Optional Local Image→Video model initialized"
    else
      warn "Optional Image→Video setup failed. Core T2V installation will continue. See $I2V_LOG"
      I2V_READY=false
    fi
  fi
fi

# --- bot environment and non-destructive .env merge ---
if [[ ! -f "$ENV_FILE" ]]; then
  [[ -f "$ENV_EXAMPLE" ]] && cp "$ENV_EXAMPLE" "$ENV_FILE" || touch "$ENV_FILE"
else
  BACKUP="$ROOT/.env.backup-$(date +%Y%m%d-%H%M%S)"
  cp "$ENV_FILE" "$BACKUP"
  log "Backed up existing .env to: $BACKUP"
fi

env_set LOCAL_VIDEO_ENABLED true
env_set LOCAL_VIDEO_PROVIDER wangp
env_set LOCAL_VIDEO_MODEL wan21_t2v_1_3b
env_set LOCAL_WAN_I2V_ENABLED "$I2V_READY"
env_set WANGP_DIR "$WANGP_DIR"
env_set WANGP_PYTHON "$WANGP_PYTHON"
env_set LOCAL_MODEL_CACHE_DIR "$MODEL_CACHE_DIR"
env_set LOCAL_VIDEO_MAX_CONCURRENCY 1
env_set LOCAL_VIDEO_WIDTH 832
env_set LOCAL_VIDEO_HEIGHT 480
env_set LOCAL_VIDEO_FRAMES "$RUNTIME_FRAMES"
env_set LOCAL_VIDEO_STEPS "$RUNTIME_STEPS"
env_set LOCAL_VIDEO_GENERATION_TIMEOUT 3600
env_set LOCAL_WANGP_LOW_MEMORY_FALLBACK "$LOW_MEMORY_FALLBACK"
if [[ "$MAKE_LOCAL_DEFAULT" == true ]]; then
  env_set DEFAULT_VIDEO_PROVIDER local_wan
  env_set DEFAULT_VIDEO_MODEL wan21_t2v_1_3b
  env_set DEFAULT_GENERATION_MODE local_economy
fi

if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  log "Creating isolated Telegram-bot environment..."
  python3 -m venv "$ROOT/.venv"
fi
"$ROOT/.venv/bin/python" -m pip install --upgrade pip
"$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements.txt"

SECRETS_READY=true
TELEGRAM_VALUE="$(env_get TELEGRAM_BOT_TOKEN)"
if [[ -z "$TELEGRAM_VALUE" ]]; then
  printf '\nTELEGRAM_BOT_TOKEN is not present in .env.\n'
  read -r -s -p "Telegram bot token: " TELEGRAM_VALUE || true; printf '\n'
  if [[ -n "$TELEGRAM_VALUE" ]]; then env_set TELEGRAM_BOT_TOKEN "$TELEGRAM_VALUE"; else SECRETS_READY=false; fi
fi
GEMINI_VALUE="$(env_get GEMINI_API_KEY)"; GOOGLE_ALIAS="$(env_get GOOGLE_AI_API_KEY)"
if [[ -z "$GEMINI_VALUE" && -z "$GOOGLE_ALIAS" ]]; then
  printf '\nGEMINI_API_KEY is not present in .env. It is still required for the existing audio/storyboard reasoning pipeline.\n'
  read -r -s -p "Gemini API key: " GEMINI_VALUE || true; printf '\n'
  if [[ -n "$GEMINI_VALUE" ]]; then env_set GEMINI_API_KEY "$GEMINI_VALUE"; else SECRETS_READY=false; fi
fi

# --- real local smoke test and benchmark ---
if prompt_yes_default "Run a short local video smoke test now? Recommended."; then
  SMOKE_JSON="$STATE_DIR/smoke_settings.json"; SMOKE_OUT="$STATE_DIR/smoke_output"; SMOKE_LOG="$STATE_DIR/smoke.log"; PEAK_FILE="$STATE_DIR/peak_vram_mb.txt"
  rm -rf "$SMOKE_OUT"; mkdir -p "$SMOKE_OUT"
  create_settings_json "$SMOKE_JSON" "t2v_1.3B" 49 20 "A cinematic shot of clouds moving over mountains at sunrise, slow camera movement."
  START_TS=$(date +%s)
  if run_wangp_monitored "$SMOKE_JSON" "$SMOKE_OUT" "$SMOKE_LOG" "$PEAK_FILE" "$LOW_MEMORY_FALLBACK"; then
    SMOKE_VIDEO="$(latest_mp4 "$SMOKE_OUT")"
    [[ -n "$SMOKE_VIDEO" ]] || die "WanGP smoke test exited successfully but no MP4 was found."
    ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$SMOKE_VIDEO" >/dev/null || die "Smoke-test MP4 could not be probed."
    SMOKE_PASSED=true
  else
    if grep -Eqi 'out of memory|CUDA.*OOM' "$SMOKE_LOG"; then
      warn "Smoke test hit CUDA OOM. Applying documented low-memory profile and reducing frames/steps."
      LOW_MEMORY_FALLBACK=true; RUNTIME_FRAMES=25; RUNTIME_STEPS=15
      rm -rf "$SMOKE_OUT"; mkdir -p "$SMOKE_OUT"
      create_settings_json "$SMOKE_JSON" "t2v_1.3B" "$RUNTIME_FRAMES" "$RUNTIME_STEPS" "A cinematic shot of clouds moving over mountains at sunrise, slow camera movement."
      START_TS=$(date +%s)
      if run_wangp_monitored "$SMOKE_JSON" "$SMOKE_OUT" "$SMOKE_LOG" "$PEAK_FILE" true; then
        SMOKE_VIDEO="$(latest_mp4 "$SMOKE_OUT")"
        [[ -n "$SMOKE_VIDEO" ]] && ffprobe -v error "$SMOKE_VIDEO" >/dev/null 2>&1 && SMOKE_PASSED=true
      fi
    fi
  fi
  END_TS=$(date +%s); ELAPSED=$((END_TS-START_TS)); PEAK_VRAM="$(cat "$PEAK_FILE" 2>/dev/null || echo 0)"
  if [[ "$SMOKE_PASSED" == true ]]; then
    cp "$SMOKE_VIDEO" "$STATE_DIR/smoke_test.mp4"
    env_set LOCAL_VIDEO_FRAMES "$RUNTIME_FRAMES"
    env_set LOCAL_VIDEO_STEPS "$RUNTIME_STEPS"
    env_set LOCAL_WANGP_LOW_MEMORY_FALLBACK "$LOW_MEMORY_FALLBACK"
    GPU_NAME_VALUE="$GPU_NAME" VRAM_VALUE="$VRAM_MB" FRAMES_VALUE="$RUNTIME_FRAMES" STEPS_VALUE="$RUNTIME_STEPS" ELAPSED_VALUE="$ELAPSED" PEAK_VALUE="$PEAK_VRAM" python3 - "$BENCHMARK_FILE" <<'PY'
import datetime,json,os,sys
obj={
 "gpu":os.environ["GPU_NAME_VALUE"],
 "vram_mb":int(os.environ["VRAM_VALUE"]),
 "model":"Wan 2.1 T2V 1.3B",
 "app_model_id":"wan21_t2v_1_3b",
 "resolution":"832x480",
 "frames":int(os.environ["FRAMES_VALUE"]),
 "steps":int(os.environ["STEPS_VALUE"]),
 "generation_seconds":int(os.environ["ELAPSED_VALUE"]),
 "peak_gpu_memory_used_mb":int(os.environ.get("PEAK_VALUE") or 0),
 "tested_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
open(sys.argv[1],"w",encoding="utf-8").write(json.dumps(obj,indent=2)+"\n")
PY
    printf '\n✅ Local video generation successful\n\nOutput:\n%s\n\nGeneration time:\n%s sec\n\nPeak GPU memory used (nvidia-smi):\n%s MiB\n\n' "$STATE_DIR/smoke_test.mp4" "$ELAPSED" "$PEAK_VRAM"
  else
    warn "Local smoke test failed. See $SMOKE_LOG"
  fi
else
  warn "Smoke test was skipped by user; local inference remains unverified."
fi

# --- final validation / state ---
chmod +x "$ROOT/start_bot.sh"
bash -n "$ROOT/setup_local_ai.sh"
bash -n "$ROOT/start_bot.sh"
if command -v shellcheck >/dev/null 2>&1; then
  shellcheck "$ROOT/setup_local_ai.sh" "$ROOT/start_bot.sh" "$ROOT/scripts/test_local_video.sh" || warn "shellcheck reported style/static warnings; runtime validation continues because bash syntax checks passed."
fi

if [[ "$MODEL_READY" == true && "$SMOKE_PASSED" == true && "$SECRETS_READY" == true ]]; then INSTALL_STATUS="ready"; else INSTALL_STATUS="partial"; fi
write_state "$INSTALL_STATUS" "$SMOKE_PASSED"

if prompt_no_default "Create desktop launcher?"; then
  DESKTOP_DIR="$HOME/.local/share/applications"; mkdir -p "$DESKTOP_DIR"
  cat > "$DESKTOP_DIR/ai-music-video-bot.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=AI Music Video Bot
Comment=Start Telegram AI Music Video Bot
Exec=$ROOT/start_bot.sh
Path=$ROOT
Terminal=true
Categories=Utility;
EOF
  chmod +x "$DESKTOP_DIR/ai-music-video-bot.desktop"
  log "Desktop launcher created: $DESKTOP_DIR/ai-music-video-bot.desktop"
fi

printf '\n========================================\n'
if [[ "$INSTALL_STATUS" == ready ]]; then
  printf ' LOCAL AI INSTALLATION COMPLETE\n'
else
  printf ' INSTALLATION PARTIALLY COMPLETE\n'
fi
printf '========================================\n\n'
printf 'GPU:\n%s\n\nVRAM:\n%s MiB\n\nBackend:\nWanGP\n\nModel:\nWan 2.1 T2V 1.3B\n\nModel status:\n%s\n\nCUDA:\nWorking\n\nLocal generation:\n%s\n\nSmoke test:\n%s\n\nBot integration:\nConfigured\n\nDefault video provider:\n%s\n\nVideo API generation cost:\n$0.00\n\nStart bot:\n\n./start_bot.sh\n' \
  "$GPU_NAME" "$VRAM_MB" "$([[ "$MODEL_READY" == true ]] && printf Installed || printf 'Not ready')" \
  "$([[ "$SMOKE_PASSED" == true ]] && printf Working || printf Unverified)" \
  "$([[ "$SMOKE_PASSED" == true ]] && printf Passed || printf 'Failed or skipped')" \
  "$([[ "$MAKE_LOCAL_DEFAULT" == true ]] && printf 'Local Wan' || printf 'Existing default preserved')"

if [[ "$INSTALL_STATUS" != ready ]]; then
  if [[ "$SMOKE_PASSED" != true ]]; then printf 'Reason: local inference was not successfully validated. Review:\n%s\n' "$STATE_DIR/smoke.log"; fi
  if [[ "$SECRETS_READY" != true ]]; then printf 'Reason: TELEGRAM_BOT_TOKEN and/or GEMINI_API_KEY is still missing from .env.\n'; fi
  printf '\n'
  exit 2
fi
