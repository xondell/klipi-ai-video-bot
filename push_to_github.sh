#!/usr/bin/env bash
set -Eeuo pipefail

REPO="xondell/ai-video-telegram-bot"
REPO_URL="https://github.com/${REPO}.git"
DESCRIPTION="Telegram bot that turns audio into AI-generated music videos with Gemini, local Wan 2.1/WanGP and FFmpeg."
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PREPARE_ONLY=0
[[ "${1:-}" == "--prepare-only" ]] && PREPARE_ONLY=1

cd "$ROOT"

say() { printf '\n\033[1;36m%s\033[0m\n' "$*"; }
ok() { printf '\033[1;32m✅ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m⚠️  %s\033[0m\n' "$*"; }
die() { printf '\033[1;31m❌ %s\033[0m\n' "$*" >&2; exit 1; }

say "AI VIDEO TELEGRAM BOT — GITHUB PUBLISHER"
printf 'Project ........ %s\n' "$ROOT"
printf 'Repository ..... %s\n' "$REPO"
printf 'Mode ........... %s\n' "$([[ $PREPARE_ONLY -eq 1 ]] && echo prepare-only || echo prepare+push)"

mkdir -p .github_backup .github/workflows
if [[ -f README.md && ! -f .github_backup/README.original.md ]]; then
  cp -a README.md .github_backup/README.original.md
fi

say "Writing polished GitHub README..."
cat > README.md <<'README_EOF'
<div align="center">

# 🎬 KLIPI — AI Video Telegram Bot

### Turn music, voice messages and audio files into complete AI-generated videos — directly from Telegram.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Telegram](https://img.shields.io/badge/Telegram-aiogram_3-26A5E4?logo=telegram&logoColor=white)](https://core.telegram.org/bots/api)
[![Gemini](https://img.shields.io/badge/Google_Gemini-AI_Reasoning-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Wan](https://img.shields.io/badge/Wan_2.1-Local_Video-111111)](https://github.com/deepbeepmeep/Wan2GP)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Video_Pipeline-007808?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Ubuntu](https://img.shields.io/badge/Ubuntu-Local_AI-E95420?logo=ubuntu&logoColor=white)](https://ubuntu.com/)

**Local Wan 2.1 generation · Gemini audio understanding · automatic storyboards · FFmpeg assembly · resumable jobs · optional cloud video providers**

[Quick start](#-quick-start) · [How it works](#-how-it-works) · [Local AI](#-local-ai-with-wan-21) · [Models](#-models) · [Configuration](#-configuration) · [Troubleshooting](#-troubleshooting)

</div>

---

## ✨ What is KLIPI?

KLIPI is an end-to-end **AI music-video generator inside Telegram**. Send a voice message, MP3, WAV, M4A, OGG or FLAC file; the bot analyzes the track, understands its rhythm and mood, creates a visual concept and storyboard, generates scene video, assembles the timeline, restores the original audio and returns the final MP4.

The project is designed around two complementary paths:

- **🖥 Local / free video generation** with **Wan 2.1 T2V 1.3B through WanGP** on a compatible NVIDIA GPU.
- **☁️ Cloud generation** with supported Gemini/Veo providers when you explicitly choose a cloud model.

The local provider never silently falls back to a paid cloud video model.

## 🚀 Highlights

| | Capability |
|---|---|
| 🎵 | DSP + Gemini audio analysis: tempo, beats, energy, structure, mood and creative direction |
| 🧠 | Automatic concept, Visual Bible and beat-aware storyboard |
| 🛡️ | Resilient Gemini flow with retry/fallback behavior for temporary API failures |
| 🖥️ | Local Wan 2.1 T2V 1.3B generation through WanGP |
| 🖼️ | Optional local Wan Fun InP Image-to-Video 1.3B |
| ☁️ | Optional Gemini Omni / Veo cloud providers |
| 🎞️ | FFmpeg normalization, crop/scale, trim/pad, scene assembly and original-audio remux |
| 📱 | Telegram-first UX with project history, settings, progress and cancellation |
| ♻️ | Persistent scene status, SHA-256 cache and resume after restart |
| 💸 | Local video provider reports **$0.00 video API cost** |
| 🔐 | `.env`, model weights, local caches and generated projects are excluded from Git |

## 🧭 How it works

```mermaid
flowchart TD
    A[Telegram audio / voice message] --> B[Audio DSP]
    B --> C[Gemini music understanding]
    C --> D[Concept + Visual Bible]
    D --> E[Beat-aware storyboard]
    E --> F[Reference image]
    F --> G{Video provider}
    G -->|Local| H[WanGP + Wan 2.1]
    G -->|Cloud optional| I[Gemini Omni / Veo]
    H --> J[Scene cache + resume]
    I --> J
    J --> K[FFmpeg normalize + assemble]
    K --> L[Original audio remux]
    L --> M[Final MP4 in Telegram]
```

### Generation pipeline

1. **Upload** — the bot accepts a supported audio file or Telegram voice message.
2. **Analyze** — FFprobe/Librosa extract deterministic audio features; Gemini adds semantic music understanding.
3. **Direct** — the reasoning layer creates a concept, continuity rules and Visual Bible.
4. **Storyboard** — scene boundaries follow the track duration and musical structure.
5. **Generate** — scenes are rendered locally with WanGP/Wan or with an explicitly selected cloud provider.
6. **Assemble** — FFmpeg builds the exact final timeline and replaces generated scene audio with the original upload.
7. **Deliver** — the completed MP4 is sent back through Telegram when it fits the configured upload limit.

## 🖥 Local AI with Wan 2.1

The repository includes an interactive Ubuntu installer for **WanGP + Wan 2.1 T2V 1.3B**. It is designed to handle the environment, model initialization and local configuration instead of asking you to manually download checkpoints.

### Tested target profile

```text
GPU:        NVIDIA RTX 3060 Laptop GPU / 6 GB VRAM class
Model:      Wan 2.1 T2V 1.3B
Backend:    WanGP
Attention:  SDPA
Profile:    low-VRAM profile 4, with profile 4.5 fallback
Source:     832×480 landscape / 480×832 portrait
Frames:     49
Steps:      20
Concurrency: 1 local scene at a time
```

The installer does **not** replace your NVIDIA driver and does **not** install a system CUDA toolkit. WanGP runs in its own isolated environment.

### Local generation modes

- **🖥 Local Economy** — selects the most important scenes for unique Wan generations and fills connective timeline segments with deterministic local FFmpeg remixes.
- **🆓 Local Free** — local Wan video generation with no paid video API call.
- **🎬 Full Local AI** — generate the local storyboard scenes with Wan where practical.

Final output is 720p-oriented. Local Wan source clips use the configured ~480p generation preset and are normalized/resized by FFmpeg; this is not presented as AI super-resolution.

## ⚡ Quick start

### 1. Clone

```bash
git clone https://github.com/xondell/ai-video-telegram-bot.git
cd ai-video-telegram-bot
```

### 2. Local AI setup on Ubuntu

```bash
chmod +x setup_local_ai.sh
./setup_local_ai.sh
```

Recommended first-run answers for a 6 GB RTX 3060-class GPU:

```text
WanGP installation directory  → press Enter
AI model/cache directory      → press Enter
Optional Image-to-Video       → N initially, or Y if you need it
Make Local Wan default        → Y
Run local smoke test          → Y
Desktop launcher              → optional
```

### 3. Start the bot

```bash
./start_bot.sh
```

That's it. The installer creates/merges `.env`, configures the local provider, validates CUDA and prepares the bot environment.

## ☁️ Cloud-only setup

If you do not need Local Wan:

```bash
sudo apt update
sudo apt install -y ffmpeg python3 python3-venv

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Then set your Telegram and Gemini credentials and run:

```bash
python -m app.main doctor
python -m app.main run
```

## 🤖 Telegram commands

| Command | Description |
|---|---|
| `/start` | Open the main menu |
| `/new` | Create a new music-video project |
| `/projects` | View your projects |
| `/settings` | View/change defaults |
| `/help` | Show help |
| `/cancel` | Cancel the current project/local generation |

Typical flow:

```text
Create music video
        ↓
Send audio / voice
        ↓
Choose format, model, mode and style
        ↓
Review concept + storyboard
        ↓
Generate
        ↓
Receive final video
```

## 🧠 Resilient AI reasoning

Temporary Gemini overloads should not make the entire project unusable. The reasoning layer contains deterministic fallbacks for concept, Visual Bible and storyboard generation, while the audio layer can preserve DSP-derived information when the semantic request fails.

This means a temporary reasoning API error can be handled without automatically switching the **video generation** to a paid provider.

## 🎥 Video formats

Supported final aspect ratios:

| Format | Typical use | Final target |
|---|---|---:|
| `16:9` | YouTube / landscape | `1280×720` |
| `9:16` | Reels / TikTok / Shorts | `720×1280` |
| `1:1` | Square social post | `720×720` |
| `4:5` | Portrait feed post | `720×900` |

Scene-duration choices include **Auto, 2, 3, 4, 5, 6, 8 and 10 seconds**. Provider-native clip durations are adapted to the storyboard and normalized by FFmpeg.

## 🧩 Models

| Purpose | Model / backend |
|---|---|
| Music understanding + reasoning | `gemini-3.7-flash` |
| Reference/keyframe image | `gemini-3.1-flash-image` |
| Local video | Wan 2.1 T2V 1.3B (`wan21_t2v_1_3b` / WanGP `t2v_1.3B`) |
| Optional local I2V | Wan Fun InP 1.3B (`wan21_fun_inp_1_3b` / `fun_inp_1.3B`) |
| Cloud video | `gemini-omni-flash-preview` |
| Economy cloud video | `veo-3.1-lite-generate-preview` |
| Fast cloud video | `veo-3.1-fast-generate-preview` |
| Quality cloud video | `veo-3.1-generate-preview` |

> Model availability and cloud pricing can change. The configuration files are the source of truth for what the current build exposes.

## 💰 Cost model

Local Wan scenes have **no video-generation API charge**. They still use your own hardware/electricity, and Gemini reasoning/image requests may have separate API usage depending on your Google account/tier.

Cloud video providers are optional and are never supposed to be invoked as a hidden fallback when a local generation fails.

## ⚙️ Configuration

Create `.env` from `.env.example` or let `setup_local_ai.sh` merge it automatically.

Required for the Telegram + Gemini reasoning flow:

```dotenv
TELEGRAM_BOT_TOKEN=
GEMINI_API_KEY=
```

Core defaults:

```dotenv
DEFAULT_REASONING_MODEL=gemini-3.7-flash
DEFAULT_IMAGE_MODEL=gemini-3.1-flash-image
DEFAULT_ASPECT_RATIO=16:9
DEFAULT_VIDEO_RESOLUTION=720p
DEFAULT_GENERATION_MODE=standard
DEFAULT_STYLE=cinematic
GEMINI_THINKING_LEVEL=medium
```

Local Wan settings are normally written by the installer:

```dotenv
LOCAL_VIDEO_ENABLED=true
LOCAL_VIDEO_PROVIDER=wangp
LOCAL_VIDEO_MODEL=wan21_t2v_1_3b
LOCAL_VIDEO_MAX_CONCURRENCY=1
LOCAL_VIDEO_WIDTH=832
LOCAL_VIDEO_HEIGHT=480
LOCAL_VIDEO_FRAMES=49
LOCAL_VIDEO_STEPS=20
LOCAL_VIDEO_GENERATION_TIMEOUT=3600
```

**Never commit your `.env`.**

## 🧱 Project structure

```text
.
├── app/
│   ├── ai/                 # Gemini client, reasoning, prompts, image generation
│   ├── audio/              # FFprobe/Librosa DSP + Gemini analyzer
│   ├── bot/                # aiogram handlers, keyboards, states
│   ├── config/             # settings, model registry, pricing
│   ├── db/                 # SQLAlchemy + SQLite
│   ├── domain/             # Pydantic schemas and enums
│   ├── jobs/               # async generation queue + worker
│   ├── local_ai/           # CUDA/WanGP diagnostics
│   ├── services/           # project/storyboard/generation services
│   ├── storage/            # files + SHA-256 cache
│   └── video/              # providers, Wan integration, FFmpeg, timeline
├── scripts/
│   └── test_local_video.sh
├── tests/
├── setup_local_ai.sh       # interactive WanGP/local-AI installer
├── start_bot.sh            # validated launcher
├── .env.example
├── requirements.txt
└── docker-compose.yml
```

## ♻️ Resume, caching and cancellation

Each generated scene has persistent status and a deterministic cache key. Local scene state includes provider/model/prompt and generation parameters, so completed work can be reused after restarts when it still matches the request.

Local generation is intentionally serialized to reduce out-of-memory risk on low-VRAM GPUs. `/cancel` targets the active project rather than indiscriminately killing every WanGP process.

## 🩺 Diagnostics

Basic doctor:

```bash
python -m app.main doctor
```

Real local video check:

```bash
./scripts/test_local_video.sh
```

The local doctor checks the GPU, VRAM, driver, PyTorch CUDA availability, WanGP checkout, model state and installer/smoke-test state.

## 🧪 Tests

```bash
python -m pytest -q
```

The test suite covers audio probing, schemas, cost estimation, timeline logic, FFmpeg behavior, cache/resume, provider registration, local command/settings generation, concurrency, timeout/cancellation and Gemini resilience.

## 🔐 Security & privacy

The repository is configured to exclude:

```text
.env
.env.backup-*
.venv/
data/
.local_ai/
.local_ai_install.json
local_ai_benchmark.json
WanGP/
models/
ckpts/
*.safetensors
*.gguf
```

The GitHub push helper also performs a staged secret scan and rejects obvious Telegram/Google API tokens before committing.

Generated audio/video project data stays in the configured local `data/` directory unless you explicitly move or upload it elsewhere.

## 🐳 Docker

Cloud-oriented bot execution can be started with:

```bash
docker compose up --build
```

For NVIDIA/WanGP local generation, the provided Ubuntu host installer is the recommended path because the local model stack has its own GPU/runtime requirements.

## 🛠 Troubleshooting

<details>
<summary><strong>Gemini returns 500 / 503 / high demand</strong></summary>

The project includes retry/fallback behavior for the reasoning pipeline. If the bot remains on one stage for an unusually long time, inspect the bot terminal logs first. A Google API error at concept/storyboard time is separate from Local Wan GPU generation.

</details>

<details>
<summary><strong>GPU stays at 0% while the bot says Analyzing</strong></summary>

That is expected before the video-generation stage. DSP/Gemini concept/storyboard work does not use WanGP. GPU activity should appear when the local video provider actually starts a WanGP scene process.

</details>

<details>
<summary><strong>WanGP hits CUDA OOM</strong></summary>

The local provider has a lower-memory fallback using WanGP profile `4.5`, SDPA, FP16 and reserved-memory tuning. Keep local concurrency at `1` on a 6 GB target GPU.

</details>

<details>
<summary><strong>Bot refuses to start after WanGP changed</strong></summary>

Run `./setup_local_ai.sh` again. The launcher deliberately requires a validated install state so an untested WanGP checkout change does not silently break local generation.

</details>

## 🗺 Roadmap

- [x] Telegram upload and project workflow
- [x] Audio DSP + Gemini analysis
- [x] Automatic concept / Visual Bible / storyboard
- [x] Local Wan 2.1 T2V generation
- [x] Low-VRAM local profile
- [x] Scene cache + resume
- [x] Targeted local cancellation
- [x] Cloud provider selection
- [x] Gemini overload resilience
- [ ] richer progress telemetry from local generation
- [ ] more local model presets
- [ ] optional web dashboard
- [ ] multi-user deployment hardening

## 🙏 Built with

- [Wan2GP / WanGP](https://github.com/deepbeepmeep/Wan2GP)
- [Google Gen AI SDK](https://github.com/googleapis/python-genai)
- [aiogram](https://github.com/aiogram/aiogram)
- [FFmpeg](https://ffmpeg.org/)
- [Librosa](https://librosa.org/)
- [SQLAlchemy](https://www.sqlalchemy.org/)

## 👤 Author

Built and maintained by **[xondell](https://github.com/xondell)**.

---

<div align="center">

**Audio in → story understood → scenes generated → video out.**

If this project helps you, consider giving the repository a ⭐.

</div>
README_EOF
ok "README.md updated"

say "Adding GitHub Actions test workflow..."
cat > .github/workflows/tests.yml <<'WORKFLOW_EOF'
name: Tests

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          cache: pip

      - name: Install FFmpeg
        run: sudo apt-get update && sudo apt-get install -y ffmpeg

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Compile check
        run: python -m compileall -q app tests

      - name: Test
        run: python -m pytest -q
WORKFLOW_EOF
ok ".github/workflows/tests.yml ready"

touch .gitignore
ensure_ignore() {
  local line="$1"
  grep -Fqx -- "$line" .gitignore || printf '%s\n' "$line" >> .gitignore
}
for rule in \
  '.env' '.env.backup-*' '.venv/' 'venv/' 'data/' '.local_ai/' \
  '.local_ai_install.json' 'local_ai_benchmark.json' 'WanGP/' 'models/' 'ckpts/' \
  '*.safetensors' '*.gguf' '*.ckpt' '*.pt' '*.pth' '*.bin' \
  '__pycache__/' '*.py[cod]' '.pytest_cache/' '*.log' '.github_backup/' 'README.before-github-*'; do
  ensure_ignore "$rule"
done

say "Checking repository safety..."
if [[ -d .git ]]; then
  mapfile -t tracked_bad < <(git ls-files | grep -E '(^|/)(\.env($|\.)|data/|\.local_ai/|models/|ckpts/)|\.(safetensors|gguf|ckpt|pth|pt)$' | grep -v -E '(^|/)\.env\.example$' || true)
  if ((${#tracked_bad[@]})); then
    warn "Removing secret/model/runtime paths from Git index only (local files are preserved):"
    printf '  %s\n' "${tracked_bad[@]}"
    git rm -r --cached --ignore-unmatch -- "${tracked_bad[@]}" >/dev/null || true
  fi
fi

bash -n setup_local_ai.sh start_bot.sh scripts/test_local_video.sh 2>/dev/null || die "Shell syntax check failed"
if command -v python3 >/dev/null 2>&1; then
  python3 -m compileall -q app tests || die "Python compile check failed"
fi
ok "Syntax/compile checks passed"

if [[ $PREPARE_ONLY -eq 1 ]]; then
  ok "Preparation complete. Nothing was pushed (--prepare-only)."
  exit 0
fi

say "Preparing Git + GitHub CLI..."
if ! command -v git >/dev/null 2>&1; then
  command -v sudo >/dev/null 2>&1 || die "git is missing and sudo is unavailable"
  sudo apt-get update
  sudo apt-get install -y git
fi

if ! command -v gh >/dev/null 2>&1; then
  warn "GitHub CLI is not installed. Installing Ubuntu package 'gh'..."
  command -v sudo >/dev/null 2>&1 || die "gh is missing and sudo is unavailable"
  sudo apt-get update
  sudo apt-get install -y gh
fi
command -v gh >/dev/null 2>&1 || die "GitHub CLI installation failed"

if ! gh auth status -h github.com >/dev/null 2>&1; then
  say "GitHub authentication is required once. A browser login will open."
  gh auth login --hostname github.com --git-protocol https --web
fi
gh auth status -h github.com >/dev/null 2>&1 || die "GitHub authentication was not completed"
ok "GitHub authenticated"

if [[ ! -d .git ]]; then
  git init
fi
git checkout -B main >/dev/null 2>&1 || git branch -M main

GH_LOGIN="$(gh api user --jq .login)"
GH_ID="$(gh api user --jq .id)"
[[ -n "$(git config --get user.name || true)" ]] || git config user.name "$GH_LOGIN"
[[ -n "$(git config --get user.email || true)" ]] || git config user.email "${GH_ID}+${GH_LOGIN}@users.noreply.github.com"

if gh repo view "$REPO" >/dev/null 2>&1; then
  ok "GitHub repository already exists"
else
  say "Creating public GitHub repository $REPO..."
  gh repo create "$REPO" --public --description "$DESCRIPTION"
  ok "Repository created"
fi

if git remote get-url origin >/dev/null 2>&1; then
  CURRENT_ORIGIN="$(git remote get-url origin)"
  if [[ "$CURRENT_ORIGIN" != "$REPO_URL" && "$CURRENT_ORIGIN" != "git@github.com:${REPO}.git" ]]; then
    warn "Changing origin from $CURRENT_ORIGIN to $REPO_URL"
    git remote set-url origin "$REPO_URL"
  fi
else
  git remote add origin "$REPO_URL"
fi

git fetch origin main >/dev/null 2>&1 || true
if git rev-parse --verify origin/main >/dev/null 2>&1 && git rev-parse --verify HEAD >/dev/null 2>&1; then
  if ! git merge-base HEAD origin/main >/dev/null 2>&1; then
    die "Remote main has unrelated history. Nothing was overwritten. Merge it manually or empty the remote repository, then rerun."
  fi
fi

say "Staging project..."
git add -A

mapfile -t staged_bad < <(git diff --cached --name-only --diff-filter=ACMR | grep -E '(^|/)(\.env($|\.)|data/|\.local_ai/|models/|ckpts/)|\.(safetensors|gguf|ckpt|pth|pt)$' | grep -v -E '(^|/)\.env\.example$' || true)
if ((${#staged_bad[@]})); then
  printf 'Forbidden staged files:\n' >&2
  printf '  %s\n' "${staged_bad[@]}" >&2
  git restore --staged . >/dev/null 2>&1 || true
  die "Secrets/models/runtime data were about to be committed; staging was cancelled"
fi

PATCH_FILE="$(mktemp)"
trap 'rm -f "$PATCH_FILE"' EXIT
git diff --cached --no-ext-diff --unified=0 > "$PATCH_FILE"
if grep -E '(^|[^A-Za-z0-9_-])AIza[0-9A-Za-z_-]{30,}([^A-Za-z0-9_-]|$)|[0-9]{7,12}:[A-Za-z0-9_-]{30,}' "$PATCH_FILE" >/dev/null; then
  git restore --staged . >/dev/null 2>&1 || true
  die "A probable Google/Telegram API token was found in staged content. Commit cancelled."
fi

while IFS= read -r -d '' path; do
  [[ -f "$path" ]] || continue
  size=$(stat -c '%s' "$path" 2>/dev/null || echo 0)
  if (( size > 90 * 1024 * 1024 )); then
    git restore --staged . >/dev/null 2>&1 || true
    die "Large file would be committed: $path ($((size/1024/1024)) MiB). Models/videos should not be in Git."
  fi
done < <(git diff --cached --name-only -z --diff-filter=ACMR)

if git diff --cached --quiet; then
  ok "No new file changes to commit"
else
  git commit -m "feat: publish KLIPI AI video Telegram bot"
  ok "Commit created"
fi

if git rev-parse --verify origin/main >/dev/null 2>&1; then
  if ! git merge-base --is-ancestor origin/main HEAD >/dev/null 2>&1; then
    say "Remote main has newer commits; rebasing local work..."
    git pull --rebase origin main || die "Rebase failed. Resolve conflicts, then rerun the script."
  fi
fi

say "Pushing main..."
git push -u origin main
ok "Code pushed to https://github.com/$REPO"

gh repo edit "$REPO" --description "$DESCRIPTION" >/dev/null 2>&1 || true
for topic in ai telegram-bot ai-video python gemini wan2-1 wangp ffmpeg local-ai nvidia; do
  gh repo edit "$REPO" --add-topic "$topic" >/dev/null 2>&1 || true
done

printf '\n========================================\n'
printf ' ✅ GITHUB PUBLISH COMPLETE\n'
printf '========================================\n'
printf 'Repository: https://github.com/%s\n' "$REPO"
printf 'Branch:     main\n'
printf 'README:     updated\n'
printf 'CI:         .github/workflows/tests.yml\n'
printf 'Secrets:    protected by .gitignore + staged token scan\n'
printf '\nTo publish later updates, just run again:\n  ./push_to_github.sh\n'
