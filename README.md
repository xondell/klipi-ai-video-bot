<div align="center">

# 🎬 KLIPI

### AI music-video generation inside Telegram

Turn a **song, voice message or audio file** into a complete AI-generated video: audio analysis → concept → Visual Bible → beat-aware storyboard → local/cloud scene generation → FFmpeg assembly → final MP4.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Telegram](https://img.shields.io/badge/Telegram-aiogram%203-26A5E4?logo=telegram&logoColor=white)](https://core.telegram.org/bots/api)
[![Gemini](https://img.shields.io/badge/Gemini-music%20reasoning-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Wan](https://img.shields.io/badge/Wan%202.1-local%20video-111111)](https://github.com/deepbeepmeep/Wan2GP)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-final%20pipeline-007808?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Pages](https://img.shields.io/badge/GitHub%20Pages-live-222?logo=github)](https://xondell.github.io/klipi-ai-video-bot/)

**Local Wan 2.1 · Gemini audio understanding · automatic storyboards · resumable jobs · optional cloud providers**

### [🌐 Open project website](https://xondell.github.io/klipi-ai-video-bot/)

</div>

---

## ✨ What KLIPI does

KLIPI is an end-to-end **Telegram AI music-video generator**.

It accepts Telegram voice messages and common audio formats such as MP3, WAV, M4A, OGG and FLAC, then builds the video automatically:

```mermaid
flowchart TD
    A[🎵 Audio / voice] --> B[📊 FFprobe + Librosa DSP]
    B --> C[🧠 Gemini music understanding]
    C --> D[🎨 Concept + Visual Bible]
    D --> E[🥁 Beat-aware storyboard]
    E --> F{🎬 Video provider}
    F -->|Local| G[🖥 WanGP + Wan 2.1]
    F -->|Optional cloud| H[☁ Gemini Omni / Veo]
    G --> I[♻ Scene cache + resume]
    H --> I
    I --> J[🎞 FFmpeg assembly]
    J --> K[🎧 Original audio remux]
    K --> L[📱 Final MP4 in Telegram]
```

The local video provider does **not silently switch to paid cloud generation**.

## 🚀 Current capabilities

| Feature | Implementation |
|---|---|
| 🎵 Audio analysis | FFprobe / Librosa DSP + Gemini semantic understanding |
| 🧠 Creative planning | Concept, continuity rules and Visual Bible |
| 🥁 Storyboarding | Beat-aware scene plan |
| 🖥 Local generation | Wan 2.1 T2V 1.3B through WanGP |
| 🖼 Local I2V | Optional Wan Fun InP 1.3B |
| ☁ Cloud generation | Gemini Omni / Veo when explicitly selected |
| 🎞 Assembly | FFmpeg crop / scale / trim / pad / concat / remux |
| ♻ Reliability | Persistent scene state, SHA-256 cache and resume |
| 🛑 Cancellation | Targeted project/local-generation cancellation |
| 💸 Local video API cost | `$0.00` |
| 📱 UX | Telegram projects, settings, progress and commands |
| 🔐 Safety | Secrets, weights, caches and generated media excluded from Git |

## 🖥 Local AI with Wan 2.1

The repository includes `setup_local_ai.sh`, an interactive Ubuntu setup path for **WanGP + Wan 2.1 T2V 1.3B**.

Current low-VRAM target profile:

```text
GPU class    NVIDIA RTX 3060 Laptop / ~6 GB VRAM
Backend      WanGP
Model        Wan 2.1 T2V 1.3B
Attention    SDPA
Profile      4, with 4.5 low-memory fallback
Landscape    832×480 source
Portrait     480×832 source
Frames       49
Steps        20
Concurrency  1 local scene
```

Local modes include:

- **Local Economy** — important scenes are generated with Wan; connective segments can use deterministic local FFmpeg treatment.
- **Local Free** — local Wan video generation without a paid video API.
- **Full Local AI** — local storyboard-scene generation where practical.

Final output is 720p-oriented.

## ⚡ Quick start

```bash
git clone https://github.com/xondell/klipi-ai-video-bot.git
cd klipi-ai-video-bot

chmod +x setup_local_ai.sh start_bot.sh
./setup_local_ai.sh
./start_bot.sh
```

> This clone URL is intentionally the current KLIPI repository. Older documentation referenced `ai-video-telegram-bot`.

## ☁ Cloud-only setup

```bash
sudo apt update
sudo apt install -y ffmpeg python3 python3-venv

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

cp .env.example .env
```

Required credentials:

```dotenv
TELEGRAM_BOT_TOKEN=
GEMINI_API_KEY=
```

Run:

```bash
python -m app.main doctor
python -m app.main run
```

## 🤖 Telegram commands

| Command | Action |
|---|---|
| `/start` | Main menu |
| `/new` | New video project |
| `/projects` | Saved projects |
| `/settings` | Defaults and settings |
| `/help` | Help |
| `/cancel` | Cancel current project / local generation |

Typical flow:

```text
Create music video
       ↓
Send audio / voice
       ↓
Choose format + model + mode + style
       ↓
Review concept + storyboard
       ↓
Generate
       ↓
Receive final MP4
```

## 📐 Output formats

| Ratio | Use | Target |
|---|---|---:|
| `16:9` | YouTube / presentation | `1280×720` |
| `9:16` | Reels / TikTok / Shorts | `720×1280` |
| `1:1` | Square social | `720×720` |
| `4:5` | Portrait feed | `720×900` |

Scene-duration choices include **Auto, 2, 3, 4, 5, 6, 8 and 10 seconds**.

## 🧩 Current model registry

| Purpose | Model / backend |
|---|---|
| Music reasoning | `gemini-3.7-flash` |
| Reference image | `gemini-3.1-flash-image` |
| Local video | `wan21_t2v_1_3b` / WanGP `t2v_1.3B` |
| Optional local I2V | `wan21_fun_inp_1_3b` |
| Cloud video | `gemini-omni-flash-preview` |
| Economy cloud | `veo-3.1-lite-generate-preview` |
| Fast cloud | `veo-3.1-fast-generate-preview` |
| Quality cloud | `veo-3.1-generate-preview` |

Availability and cloud pricing may change; repository configuration is the source of truth.

## 🧱 Project structure

```text
.
├── app/
│   ├── ai/           # Gemini client, reasoning, prompts, image generation
│   ├── audio/        # DSP + semantic music analysis
│   ├── bot/          # aiogram handlers, keyboards, states
│   ├── config/       # settings, model registry, pricing
│   ├── db/           # SQLAlchemy + SQLite
│   ├── domain/       # schemas and enums
│   ├── jobs/         # async generation queue + worker
│   ├── local_ai/     # CUDA / WanGP diagnostics
│   ├── services/     # project / storyboard / generation services
│   ├── storage/      # files + SHA-256 cache
│   └── video/        # providers, Wan integration, FFmpeg
├── docs/             # GitHub Pages site
├── scripts/
│   └── test_local_video.sh
├── tests/
├── setup_local_ai.sh
├── start_bot.sh
├── .env.example
├── requirements.txt
└── docker-compose.yml
```

## 🧪 Diagnostics & tests

```bash
python -m app.main doctor
./scripts/test_local_video.sh
python -m pytest -q
```

GitHub Actions runs compile/tests for pushes and pull requests to `main`.

## 🔐 Security

Never commit:

```text
.env
.env.backup-*
.venv/
data/
.local_ai/
WanGP/
models/
ckpts/
*.safetensors
*.gguf
*.mp4
*.mov
*.mkv
*.webm
```

## 🗺 Roadmap

- [x] Telegram upload/project workflow
- [x] Audio DSP + Gemini analysis
- [x] Concept / Visual Bible / storyboard
- [x] Local Wan 2.1 generation
- [x] Low-VRAM profile
- [x] Cache + resume
- [x] Targeted cancellation
- [x] Explicit cloud providers
- [x] Gemini overload resilience
- [ ] richer local progress telemetry
- [ ] more local model presets
- [ ] optional web dashboard
- [ ] multi-user deployment hardening

## Configuration and implementation guide

Use [.env.example](.env.example) as the configuration reference and [app/main.py](app/main.py) for the command-line entry point. The cloud setup and the local Wan setup are separate paths; choose one before installing model assets.

[requirements.txt](requirements.txt) lists Python dependencies, [docker-compose.yml](docker-compose.yml) contains the container setup, and [.github/workflows/tests.yml](.github/workflows/tests.yml) defines the automated checks.

The diagnostic command is `python -m app.main doctor`; starting the bot uses `python -m app.main run`. Generating a video additionally requires the configured model/provider and credentials described above.

---

<div align="center">

## Speak it. Play it. **KLIPI builds the visuals.**

[🌐 Website](https://xondell.github.io/klipi-ai-video-bot/) · [📦 Repository](https://github.com/xondell/klipi-ai-video-bot)

</div>

## Локальная проверка текущей копии

Из корня репозитория:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Откройте [http://127.0.0.1:8000](http://127.0.0.1:8000). Команда обслуживает статические файлы; она не запускает отдельный API или обработчик заявок.

Файлы точки входа: [docs/404.html](docs/404.html) · [docs/index.html](docs/index.html).

После правок проверьте переходы, кнопки и узкий экран. Если используются 3D-сцены, дополнительно проверьте вращение, масштаб и режим без WebGL.
