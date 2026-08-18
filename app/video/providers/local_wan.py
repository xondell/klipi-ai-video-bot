from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import signal
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable

from app.domain.schemas import GeneratedScene, Scene, VideoGenerationSettings

log = logging.getLogger(__name__)

LOCAL_WAN_MODEL_ID = "wan21_t2v_1_3b"
LOCAL_WAN_I2V_MODEL_ID = "wan21_fun_inp_1_3b"
WANGP_T2V_MODEL_TYPE = "t2v_1.3B"
WANGP_I2V_MODEL_TYPE = "fun_inp_1.3B"


class LocalProviderUnavailable(RuntimeError):
    pass


class LocalGenerationError(RuntimeError):
    pass


class LocalGenerationTimeout(LocalGenerationError):
    pass


@dataclass(slots=True, frozen=True)
class LocalWanConfig:
    wangp_dir: Path
    wangp_python: Path
    hf_cache_dir: Path | None = None
    width: int = 832
    height: int = 480
    frames: int = 49
    steps: int = 20
    timeout_seconds: int = 3600
    max_concurrency: int = 1
    verbose: int = 1
    low_memory_fallback: bool = False

    @property
    def wgp_script(self) -> Path:
        return self.wangp_dir / "wgp.py"


ProgressHook = Callable[[int, int, str], Awaitable[None] | None]


class WanGPSettingsBuilder:
    """Build the minimal current WanGP headless settings schema.

    These keys are deliberately kept to fields consumed by WanGP's exported-settings
    loader: model_type, prompt, resolution, video_length, num_inference_steps and seed.
    WanGP fills the rest from the selected model's defaults.
    """

    @staticmethod
    def resolution(aspect_ratio: str, width: int = 832, height: int = 480) -> str:
        if aspect_ratio in {"9:16", "4:5"}:
            return f"{height}x{width}"
        return f"{width}x{height}"

    @classmethod
    def build(
        cls,
        scene: Scene,
        settings: VideoGenerationSettings,
        config: LocalWanConfig,
        *,
        reference_images: list[Path] | None = None,
        seed: int = -1,
    ) -> dict:
        i2v = settings.video_model == LOCAL_WAN_I2V_MODEL_ID
        payload: dict[str, object] = {
            "model_type": WANGP_I2V_MODEL_TYPE if i2v else WANGP_T2V_MODEL_TYPE,
            "prompt": scene.prompt,
            "resolution": cls.resolution(settings.aspect_ratio, config.width, config.height),
            "video_length": int(config.frames),
            "num_inference_steps": int(config.steps),
            "seed": int(seed),
        }
        if i2v:
            refs = [Path(p) for p in (reference_images or []) if Path(p).exists()]
            if not refs:
                raise LocalGenerationError("Local Image→Video requires a reference image")
            # image_start is the current WanGP settings key for the starting frame.
            payload["image_start"] = str(refs[0].resolve())
        return payload


class WanGPCommandBuilder:
    @staticmethod
    def build(
        config: LocalWanConfig,
        settings_json: Path,
        output_dir: Path,
        *,
        dry_run: bool = False,
        low_memory_fallback: bool = False,
    ) -> list[str]:
        profile = "4.5" if low_memory_fallback else "4"
        cmd = [
            str(config.wangp_python),
            str(config.wgp_script),
            "--process",
            str(settings_json),
            "--output-dir",
            str(output_dir),
            "--verbose",
            str(config.verbose),
            "--profile",
            profile,
            "--attention",
            "sdpa",
        ]
        if dry_run:
            cmd.append("--dry-run")
        if low_memory_fallback:
            # All flags below are documented by WanGP as basic/minimum-memory fallbacks.
            cmd.extend(["--fp16", "--perc-reserved-mem-max", "0.2"])
        return cmd


class LocalWanVideoProvider:
    provider_id = "local_wan"
    is_local = True

    _progress_re = re.compile(r"\[(\d+)\s*/\s*(\d+)\]\s*(.*)", re.I)

    def __init__(self, config: LocalWanConfig, *, progress_hook: ProgressHook | None = None):
        self.config = config
        self.progress_hook = progress_hook
        self._sem = asyncio.Semaphore(max(1, config.max_concurrency))
        self._active: dict[tuple[str, int], asyncio.subprocess.Process] = {}
        self._active_lock = asyncio.Lock()
        self.gpu_name = self._detect_gpu_name()

    @staticmethod
    def _detect_gpu_name() -> str:
        try:
            p=subprocess.run(["nvidia-smi","--query-gpu=name","--format=csv,noheader"],capture_output=True,text=True,timeout=4,check=False)
            if p.returncode==0 and p.stdout.strip(): return p.stdout.strip().splitlines()[0].strip()
        except Exception:
            pass
        return "Local NVIDIA GPU"

    def availability_error(self) -> str | None:
        if not self.config.wangp_dir.exists():
            return f"WanGP directory not found: {self.config.wangp_dir}"
        if not self.config.wgp_script.exists():
            return f"WanGP launcher not found: {self.config.wgp_script}"
        if not self.config.wangp_python.exists():
            return f"WanGP Python not found: {self.config.wangp_python}"
        return None

    def model_definition_path(self, model_id: str = LOCAL_WAN_MODEL_ID) -> Path:
        name = "fun_inp_1.3B.json" if model_id == LOCAL_WAN_I2V_MODEL_ID else "t2v_1.3B.json"
        return self.config.wangp_dir / "defaults" / name

    def model_definition(self, model_id: str = LOCAL_WAN_MODEL_ID) -> dict | None:
        path = self.model_definition_path(model_id)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def expected_model_filenames(self, model_id: str = LOCAL_WAN_MODEL_ID) -> list[str]:
        data = self.model_definition(model_id) or {}
        urls = ((data.get("model") or {}).get("URLs") or [])
        return [str(url).rsplit("/", 1)[-1].split("?", 1)[0] for url in urls if url]

    def model_files_present(self, model_id: str = LOCAL_WAN_MODEL_ID) -> bool:
        names = self.expected_model_filenames(model_id)
        if not names:
            return False
        # WanGP owns its model layout. Search by the official filename instead of
        # coupling the bot to a particular ckpts/cache directory.
        roots=[self.config.wangp_dir]
        if self.config.hf_cache_dir and self.config.hf_cache_dir.exists(): roots.append(self.config.hf_cache_dir)
        for name in names:
            found=False
            for root in roots:
                try:
                    if next(root.rglob(name), None) is not None:
                        found=True; break
                except OSError:
                    continue
            if not found: return False
        return True

    @staticmethod
    def _project_root_from_output(output_path: Path) -> Path:
        p = output_path.resolve()
        # Expected: <project>/scenes/raw/scene_XXX.mp4
        if len(p.parents) >= 3 and p.parent.name == "raw" and p.parent.parent.name == "scenes":
            return p.parents[2]
        return p.parent

    @staticmethod
    def _newest_mp4(output_dir: Path, started_at: float) -> Path | None:
        candidates = [p for p in output_dir.rglob("*.mp4") if p.is_file()]
        if not candidates:
            return None
        fresh = [p for p in candidates if p.stat().st_mtime >= started_at - 2]
        # Never accept a stale file from an earlier attempt when the current WanGP
        # process returned success but produced nothing new. Resume/cache is handled
        # above the provider, so a generation call must produce a fresh artifact.
        return max(fresh, key=lambda p: p.stat().st_mtime) if fresh else None

    async def _terminate(self, process: asyncio.subprocess.Process) -> None:
        if process.returncode is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.terminate()
            await asyncio.wait_for(process.wait(), timeout=10)
        except Exception:
            try:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            except Exception:
                pass
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except Exception:
                pass

    async def cancel_project(self, project_id: str, scene_id: int | None = None) -> int:
        async with self._active_lock:
            matches = [
                (key, proc)
                for key, proc in self._active.items()
                if key[0] == project_id and (scene_id is None or key[1] == scene_id)
            ]
        for _, proc in matches:
            await self._terminate(proc)
        return len(matches)

    async def _run_process(
        self,
        *,
        project_id: str,
        scene_id: int,
        command: list[str],
        log_path: Path,
        env: dict[str, str],
    ) -> tuple[int, str]:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        proc = await asyncio.create_subprocess_exec(
            *command,
            cwd=str(self.config.wangp_dir),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=(os.name == "posix"),
        )
        key = (project_id, scene_id)
        async with self._active_lock:
            self._active[key] = proc
        tail: list[str] = []
        try:
            async def pump() -> None:
                assert proc.stdout is not None
                with log_path.open("a", encoding="utf-8", errors="replace") as fh:
                    while True:
                        raw = await proc.stdout.readline()
                        if not raw:
                            break
                        line = raw.decode(errors="replace").rstrip("\r\n")
                        fh.write(line + "\n")
                        fh.flush()
                        tail.append(line)
                        if len(tail) > 120:
                            del tail[:40]
                        match = self._progress_re.search(line)
                        if match and self.progress_hook:
                            done, total = int(match.group(1)), int(match.group(2))
                            phase = (match.group(3) or "WanGP").strip() or "WanGP"
                            result = self.progress_hook(done, total, phase)
                            if asyncio.iscoroutine(result):
                                await result

            pump_task = asyncio.create_task(pump())
            try:
                await asyncio.wait_for(proc.wait(), timeout=self.config.timeout_seconds)
            except TimeoutError as exc:
                await self._terminate(proc)
                raise LocalGenerationTimeout(
                    f"WanGP scene {scene_id} exceeded {self.config.timeout_seconds}s timeout"
                ) from exc
            finally:
                await pump_task
            return int(proc.returncode or 0), "\n".join(tail)
        finally:
            async with self._active_lock:
                self._active.pop(key, None)

    async def generate_scene(
        self,
        scene: Scene,
        settings: VideoGenerationSettings,
        output_path: Path,
        reference_images: list[Path] | None = None,
    ) -> GeneratedScene:
        unavailable = self.availability_error()
        if unavailable:
            raise LocalProviderUnavailable(unavailable + ". Run ./setup_local_ai.sh")

        project_root = self._project_root_from_output(output_path)
        project_id = project_root.name
        job_dir = project_root / "local_generation" / f"{scene.id:03d}"
        output_dir = job_dir / "wangp_output"
        settings_path = job_dir / "settings.json"
        status_path = job_dir / "status.json"
        log_path = job_dir / "generation.log"
        job_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = WanGPSettingsBuilder.build(scene, settings, self.config, reference_images=reference_images)
        settings_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        status_path.write_text(json.dumps({"status": "queued", "scene_id": scene.id}, indent=2), encoding="utf-8")

        env = os.environ.copy()
        if self.config.hf_cache_dir:
            self.config.hf_cache_dir.mkdir(parents=True, exist_ok=True)
            env["HF_HOME"] = str(self.config.hf_cache_dir)
            env["HUGGINGFACE_HUB_CACHE"] = str(self.config.hf_cache_dir / "hub")
        env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

        command = WanGPCommandBuilder.build(self.config, settings_path, output_dir, low_memory_fallback=self.config.low_memory_fallback)
        request = {
            "provider": self.provider_id,
            "app_model_id": settings.video_model,
            "wangp_model_type": payload["model_type"],
            "resolution": payload["resolution"],
            "frames": payload["video_length"],
            "steps": payload["num_inference_steps"],
            "command": command,
        }
        (job_dir / "request.json").write_text(json.dumps(request, indent=2, ensure_ascii=False), encoding="utf-8")

        started = time.time()
        status_path.write_text(json.dumps({"status": "generating", "started_at": started}, indent=2), encoding="utf-8")
        async with self._sem:
            rc, tail = await self._run_process(
                project_id=project_id,
                scene_id=scene.id,
                command=command,
                log_path=log_path,
                env=env,
            )

        if rc != 0:
            status_path.write_text(json.dumps({"status": "failed", "exit_code": rc}, indent=2), encoding="utf-8")
            raise LocalGenerationError(f"WanGP exited with code {rc}: {tail[-1600:]}")

        generated = self._newest_mp4(output_dir, started)
        if generated is None:
            status_path.write_text(json.dumps({"status": "failed", "error": "no mp4 output"}, indent=2), encoding="utf-8")
            raise LocalGenerationError(f"WanGP completed scene {scene.id} but produced no MP4")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(generated, output_path)
        elapsed = time.time() - started
        status_path.write_text(
            json.dumps(
                {
                    "status": "generated",
                    "exit_code": rc,
                    "duration_seconds": round(elapsed, 3),
                    "output": str(output_path),
                    "wangp_output": str(generated),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        log.info(
            "local Wan scene generated",
            extra={
                "project_id": project_id,
                "scene_id": scene.id,
                "provider": self.provider_id,
                "model": settings.video_model,
                "duration": elapsed,
                "status": "generated",
            },
        )
        return GeneratedScene(
            scene_id=scene.id,
            path=str(output_path),
            provider=self.provider_id,
            model=settings.video_model,
            requested_duration=scene.target_duration,
        )
