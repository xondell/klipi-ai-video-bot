from __future__ import annotations

import asyncio
import importlib.util
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from app.config.models import LOCAL_WAN_I2V_MODEL, LOCAL_WAN_MODEL, VIDEO_MODELS
from app.config.settings import Settings
from app.local_ai.diagnostics import (
    build_local_provider,
    load_install_state,
    local_model_status,
    query_nvidia,
    wangp_runtime_versions,
)


@dataclass(slots=True)
class Check:
    name: str
    ok: bool
    detail: str = ""


def _line(c: Check) -> str:
    state = "OK" if c.ok else "FAIL"
    return f"{c.name:<22} {state:<4}" + (f"  {c.detail}" if c.detail else "")


def _binary(name: str) -> Check:
    path = shutil.which(name)
    if not path:
        return Check(name.capitalize(), False, "not found in PATH")
    try:
        out = subprocess.run(
            [path, "-version"], capture_output=True, text=True, timeout=5, check=False
        ).stdout.splitlines()[0]
    except Exception:
        out = path
    return Check(name.capitalize(), True, out[:120])


async def _run_local_smoke(s: Settings) -> Check:
    provider = build_local_provider(s)
    if not provider:
        return Check("Local generation", False, "Local Wan is not configured")
    try:
        from app.domain.schemas import Scene, VideoGenerationSettings

        root = s.data_dir / "projects" / "doctor-local-smoke"
        output = root / "scenes" / "raw" / "scene_001.mp4"
        output.parent.mkdir(parents=True, exist_ok=True)
        scene = Scene(
            id=1,
            start_time=0,
            end_time=2,
            target_duration=2,
            section="smoke",
            description="Clouds over mountains",
            subject="clouds and mountains",
            action="clouds move slowly over mountain peaks",
            environment="mountains at sunrise",
            shot_type="wide shot",
            camera_position="eye level",
            camera_movement="slow cinematic push",
            lens="35mm",
            lighting="sunrise",
            mood="calm",
            prompt="A cinematic shot of clouds moving over mountains at sunrise, slow camera movement. No text.",
        )
        cfg = VideoGenerationSettings(
            aspect_ratio="16:9",
            resolution="720p",
            video_model=LOCAL_WAN_MODEL,
            generation_mode="local_economy",
        )
        await provider.generate_scene(scene, cfg, output, [])
        if not output.exists() or output.stat().st_size == 0:
            return Check("Local generation", False, "WanGP returned no usable MP4")
        return Check("Local generation", True, str(output))
    except Exception as exc:
        return Check("Local generation", False, str(exc)[:220])


async def run_doctor(
    settings: Settings | None = None, *, live: bool = True, local_video_test: bool = False
) -> int:
    s = settings or Settings()
    s.ensure_dirs()
    checks: list[Check] = []
    checks.append(Check("Python", sys.version_info >= (3, 11), platform.python_version()))
    checks.extend([_binary("ffmpeg"), _binary("ffprobe")])
    for mod, label in [("aiogram", "aiogram"), ("google.genai", "google-genai"), ("aiosqlite", "aiosqlite")]:
        found = importlib.util.find_spec(mod) is not None
        checks.append(Check(label, found, "installed" if found else "missing; pip install -r requirements.txt"))

    try:
        from app.db.session import create_engine_and_session, init_db

        engine, _ = create_engine_and_session(s.database_url)
        await init_db(engine)
        await engine.dispose()
        checks.append(Check("Database", True, s.database_url))
    except Exception as exc:
        checks.append(Check("Database", False, str(exc)[:180]))

    checks.append(
        Check(
            "Telegram token",
            bool(s.telegram_bot_token),
            "configured" if s.telegram_bot_token else "TELEGRAM_BOT_TOKEN is missing",
        )
    )
    checks.append(
        Check(
            "Gemini API",
            bool(s.gemini_api_key),
            "configured" if s.gemini_api_key else "GEMINI_API_KEY is missing",
        )
    )

    if live and s.telegram_bot_token and importlib.util.find_spec("aiogram"):
        try:
            from aiogram import Bot

            bot = Bot(s.telegram_bot_token)
            me = await bot.get_me()
            await bot.session.close()
            checks.append(Check("Telegram live", True, f"@{me.username}"))
        except Exception as exc:
            checks.append(Check("Telegram live", False, str(exc)[:180]))

    client = None
    if live and s.gemini_api_key and importlib.util.find_spec("google.genai"):
        try:
            from app.ai.client import GoogleClient

            gc = GoogleClient(s.gemini_api_key)
            client = gc.client
            resp = await asyncio.to_thread(
                client.interactions.create,
                model=s.default_reasoning_model,
                input="Reply with exactly OK",
                generation_config={"thinking_level": "low"},
                store=False,
            )
            checks.append(
                Check("Reasoning model", bool(getattr(resp, "output_text", None)), s.default_reasoning_model)
            )
        except Exception as exc:
            checks.append(
                Check("Reasoning model", False, f"{s.default_reasoning_model}: {str(exc)[:140]}")
            )
        if client is not None:
            try:
                info = await asyncio.to_thread(client.models.get, model=s.default_image_model)
                checks.append(Check("Image model", info is not None, s.default_image_model))
            except Exception as exc:
                checks.append(Check("Image model", False, f"{s.default_image_model}: {str(exc)[:140]}"))
            for cfg in VIDEO_MODELS.values():
                if not cfg["id"].startswith("veo-"):
                    continue
                try:
                    await asyncio.to_thread(client.models.get, model=cfg["id"])
                    checks.append(Check(cfg["label"].lstrip("🎬🚀💸 "), True, cfg["id"]))
                except Exception as exc:
                    checks.append(Check(cfg["label"].lstrip("🎬🚀💸 "), False, str(exc)[:140]))

    local_checks: list[Check] = []
    if s.local_video_enabled:
        gpu = query_nvidia()
        local_checks.append(Check("GPU", gpu is not None, gpu.name if gpu else "nvidia-smi unavailable"))
        local_checks.append(
            Check(
                "VRAM",
                bool(gpu and gpu.vram_mb >= 6000),
                f"{gpu.vram_mb} MiB" if gpu else "unknown",
            )
        )
        if gpu:
            local_checks.append(Check("NVIDIA driver", True, gpu.driver))
            local_checks.append(Check("Driver CUDA", gpu.cuda != "unknown", gpu.cuda))
            local_checks.append(
                Check(
                    "GPU temperature",
                    gpu.temperature_c is not None,
                    f"{gpu.temperature_c} °C (monitoring only; no power/driver changes)" if gpu.temperature_c is not None else "unavailable",
                )
            )
        provider = build_local_provider(s)
        if provider:
            err = provider.availability_error()
            local_checks.append(Check("WanGP", err is None, str(provider.config.wangp_dir) if not err else err))
            runtime = wangp_runtime_versions(provider) if not err else {}
            cuda_ok = runtime.get("cuda_available") == "True"
            local_checks.append(
                Check(
                    "WanGP Python",
                    bool(runtime.get("python")),
                    runtime.get("python", runtime.get("runtime_error", "unavailable"))[:180],
                )
            )
            local_checks.append(
                Check(
                    "Torch CUDA",
                    cuda_ok,
                    f"torch {runtime.get('torch','?')} / CUDA {runtime.get('torch_cuda','?')} / {runtime.get('gpu','?')}",
                )
            )
            install_state = load_install_state(Path.cwd())
            model_ok, model_detail = local_model_status(provider)
            state_same_install = (
                install_state.get("model_status") == "installed"
                and Path(str(install_state.get("wangp_dir", ""))).expanduser() == provider.config.wangp_dir
                and bool(runtime.get("commit"))
                and install_state.get("wangp_commit") == runtime.get("commit")
            )
            if not model_ok and state_same_install:
                # WanGP owns its cache layout, which may change between versions. A prior
                # successful installer initialization for this exact checkout is stronger
                # evidence than guessing a checkpoint directory from the bot.
                model_ok = True
                model_detail = "installer initialized model; WanGP-managed cache layout"
            local_checks.append(Check("Wan 1.3B", model_ok, model_detail))
            if runtime.get("commit"):
                local_checks.append(Check("WanGP commit", True, runtime["commit"][:12]))
        else:
            local_checks.extend(
                [Check("WanGP", False, "WANGP_DIR/WANGP_PYTHON missing"), Check("Wan 1.3B", False, "not configured")]
            )
        install_state = load_install_state(Path.cwd())
        smoke_ok = bool(install_state.get("smoke_test")) and install_state.get("status") == "ready"
        local_checks.append(
            Check(
                "Local generation",
                smoke_ok,
                "installer smoke test passed" if smoke_ok else "not yet validated on this machine",
            )
        )
        if local_video_test:
            local_checks = [c for c in local_checks if c.name != "Local generation"]
            local_checks.append(await _run_local_smoke(s))
    else:
        local_checks.append(Check("Local AI", True, "disabled/not installed; run ./setup_local_ai.sh to enable"))

    print("Music Video Bot doctor\n")
    for c in checks:
        print(_line(c))
    print("\nLocal AI:")
    for c in local_checks:
        print(_line(c))

    required_names = {
        "Python",
        "Ffmpeg",
        "Ffprobe",
        "aiogram",
        "google-genai",
        "aiosqlite",
        "Database",
        "Telegram token",
        "Gemini API",
    }
    failed_required = [c for c in checks if c.name in required_names and not c.ok]
    if s.local_video_enabled:
        failed_required += [
            c for c in local_checks if c.name in {"GPU", "VRAM", "WanGP", "Torch CUDA", "Wan 1.3B", "Local generation"} and not c.ok
        ]
    return 1 if failed_required else 0
