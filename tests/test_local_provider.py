from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import pytest

from app.domain.schemas import Scene, VideoGenerationSettings
from app.video.providers.local_wan import (
    LOCAL_WAN_MODEL_ID,
    LocalGenerationError,
    LocalGenerationTimeout,
    LocalProviderUnavailable,
    LocalWanConfig,
    LocalWanVideoProvider,
    WanGPCommandBuilder,
    WanGPSettingsBuilder,
)


def scene(i: int = 1) -> Scene:
    return Scene(
        id=i,
        start_time=0,
        end_time=2,
        target_duration=2,
        section="verse",
        description="test",
        subject="clouds",
        action="moving",
        environment="mountains",
        shot_type="wide",
        camera_position="eye",
        camera_movement="slow push",
        lens="35mm",
        lighting="sunrise",
        mood="calm",
        prompt="A cinematic shot of clouds moving over mountains at sunrise.",
    )


def fake_wangp(tmp_path: Path, sleep: float = 0.0, fail: bool = False) -> LocalWanConfig:
    root = tmp_path / "WanGP"
    root.mkdir()
    (root / "defaults").mkdir()
    (root / "defaults" / "t2v_1.3B.json").write_text(
        json.dumps({"model": {"URLs": ["https://example.invalid/wan.safetensors"]}})
    )
    (root / "ckpts").mkdir()
    (root / "ckpts" / "wan.safetensors").write_bytes(b"weights")
    code = f'''import pathlib,sys,time\nargs=sys.argv\nout=pathlib.Path(args[args.index("--output-dir")+1]); out.mkdir(parents=True,exist_ok=True)\ntime.sleep({sleep})\nprint("[1/2] Denoising", flush=True)\nprint("[2/2] VAE Decoding", flush=True)\n{"sys.exit(3)" if fail else "(out/'generated.mp4').write_bytes(b'fake-mp4')"}\n'''
    (root / "wgp.py").write_text(code)
    return LocalWanConfig(
        wangp_dir=root,
        wangp_python=Path(sys.executable),
        timeout_seconds=8,
        max_concurrency=1,
    )


def test_local_provider_config(tmp_path: Path):
    cfg = fake_wangp(tmp_path)
    assert cfg.width == 832 and cfg.height == 480
    assert cfg.frames == 49 and cfg.steps == 20 and cfg.max_concurrency == 1


def test_wangp_settings_builder(tmp_path: Path):
    cfg = fake_wangp(tmp_path)
    payload = WanGPSettingsBuilder.build(
        scene(),
        VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID, aspect_ratio="16:9"),
        cfg,
    )
    assert payload == {
        "model_type": "t2v_1.3B",
        "prompt": scene().prompt,
        "resolution": "832x480",
        "video_length": 49,
        "num_inference_steps": 20,
        "seed": -1,
    }
    portrait = WanGPSettingsBuilder.build(
        scene(),
        VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID, aspect_ratio="9:16"),
        cfg,
    )
    assert portrait["resolution"] == "480x832"


def test_wangp_command_builder(tmp_path: Path):
    cfg = fake_wangp(tmp_path)
    cmd = WanGPCommandBuilder.build(cfg, tmp_path / "settings.json", tmp_path / "out")
    assert cmd[:2] == [sys.executable, str(cfg.wgp_script)]
    assert "--process" in cmd and "--output-dir" in cmd
    assert cmd[cmd.index("--profile") + 1] == "4"
    assert cmd[cmd.index("--attention") + 1] == "sdpa"
    assert "--dry-run" not in cmd
    low = WanGPCommandBuilder.build(cfg, tmp_path / "settings.json", tmp_path / "out", low_memory_fallback=True)
    assert low[low.index("--profile") + 1] == "4.5"
    assert "--fp16" in low and low[low.index("--perc-reserved-mem-max") + 1] == "0.2"


def test_local_provider_registration(tmp_path: Path):
    from app.services.generation_service import GenerationService

    cfg = fake_wangp(tmp_path)
    provider = LocalWanVideoProvider(cfg)
    obj = object.__new__(GenerationService)
    obj.local_provider = provider
    obj.client = None
    obj.poll_interval = 5
    obj.timeout_seconds = 10
    assert obj.provider(LOCAL_WAN_MODEL_ID) is provider


@pytest.mark.asyncio
async def test_local_queue():
    from app.jobs.queue import GenerationTask, JobQueue

    queue = JobQueue()
    first = GenerationTask(job_id="1", project_id="p1", telegram_user_id=1)
    second = GenerationTask(job_id="2", project_id="p2", telegram_user_id=2)
    await queue.put(first)
    await queue.put(second)
    assert (await queue.get()).job_id == "1"
    queue.task_done()
    assert (await queue.get()).job_id == "2"
    queue.task_done()


@pytest.mark.asyncio
async def test_local_single_concurrency(tmp_path: Path):
    cfg = fake_wangp(tmp_path, sleep=0.18)
    provider = LocalWanVideoProvider(cfg)
    settings = VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID)
    p1 = tmp_path / "projects" / "p1" / "scenes" / "raw" / "scene_001.mp4"
    p2 = tmp_path / "projects" / "p2" / "scenes" / "raw" / "scene_002.mp4"
    started = time.monotonic()
    await asyncio.gather(
        provider.generate_scene(scene(1), settings, p1, []),
        provider.generate_scene(scene(2), settings, p2, []),
    )
    elapsed = time.monotonic() - started
    assert elapsed >= 0.30
    assert p1.exists() and p2.exists()


@pytest.mark.asyncio
async def test_local_timeout(tmp_path: Path):
    cfg = fake_wangp(tmp_path, sleep=0.25)
    cfg = LocalWanConfig(**{**cfg.__dict__, "timeout_seconds": 0.05}) if hasattr(cfg, "__dict__") else LocalWanConfig(
        wangp_dir=cfg.wangp_dir, wangp_python=cfg.wangp_python, timeout_seconds=0.05
    )
    provider = LocalWanVideoProvider(cfg)
    with pytest.raises(LocalGenerationTimeout):
        await provider.generate_scene(
            scene(), VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID),
            tmp_path / "projects" / "timeout" / "scenes" / "raw" / "scene_001.mp4", []
        )


@pytest.mark.asyncio
async def test_local_cancel(tmp_path: Path):
    cfg = fake_wangp(tmp_path, sleep=5)
    provider = LocalWanVideoProvider(cfg)
    out = tmp_path / "projects" / "cancelme" / "scenes" / "raw" / "scene_001.mp4"
    task = asyncio.create_task(provider.generate_scene(scene(), VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID), out, []))
    for _ in range(50):
        if provider._active:
            break
        await asyncio.sleep(0.01)
    assert await provider.cancel_project("cancelme") == 1
    with pytest.raises(LocalGenerationError):
        await task


def test_local_provider_unavailable(tmp_path: Path):
    provider = LocalWanVideoProvider(LocalWanConfig(tmp_path / "missing", Path(sys.executable)))
    assert provider.availability_error()


@pytest.mark.asyncio
async def test_local_provider_unavailable_generate(tmp_path: Path):
    provider = LocalWanVideoProvider(LocalWanConfig(tmp_path / "missing", Path(sys.executable)))
    with pytest.raises(LocalProviderUnavailable):
        await provider.generate_scene(
            scene(), VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID),
            tmp_path / "projects" / "x" / "scenes" / "raw" / "scene_001.mp4", []
        )


def test_local_model_detection(tmp_path: Path):
    cfg = fake_wangp(tmp_path)
    provider = LocalWanVideoProvider(cfg)
    assert provider.model_files_present()
    (cfg.wangp_dir / "ckpts" / "wan.safetensors").unlink()
    assert not provider.model_files_present()


@pytest.mark.asyncio
async def test_local_progress_parser_reports_real_cli_phase(tmp_path: Path):
    cfg = fake_wangp(tmp_path)
    events = []

    async def hook(done, total, phase):
        events.append((done, total, phase))

    provider = LocalWanVideoProvider(cfg, progress_hook=hook)
    out = tmp_path / "projects" / "progress" / "scenes" / "raw" / "scene_001.mp4"
    await provider.generate_scene(scene(), VideoGenerationSettings(video_model=LOCAL_WAN_MODEL_ID), out, [])
    assert events == [(1, 2, "Denoising"), (2, 2, "VAE Decoding")]
