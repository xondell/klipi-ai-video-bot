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
