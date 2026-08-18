from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.config.settings import Settings
from app.video.providers.local_wan import LOCAL_WAN_MODEL_ID, LocalWanConfig, LocalWanVideoProvider


@dataclass(slots=True)
class GPUInfo:
    name: str = "unknown"
    vram_mb: int = 0
    driver: str = "unknown"
    cuda: str = "unknown"
    temperature_c: int | None = None


def query_nvidia() -> GPUInfo | None:
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        if proc.returncode:
            return None
        row = proc.stdout.strip().splitlines()[0]
        parts = [x.strip() for x in row.split(",")]
        cuda_proc = subprocess.run(
            ["nvidia-smi"], capture_output=True, text=True, timeout=8, check=False
        )
        import re

        m = re.search(r"CUDA Version:\s*([0-9.]+)", cuda_proc.stdout)
        return GPUInfo(
            name=parts[0],
            vram_mb=int(float(parts[1])),
            driver=parts[2],
            cuda=m.group(1) if m else "unknown",
            temperature_c=int(float(parts[3])) if len(parts) > 3 and parts[3] else None,
        )
    except Exception:
        return None


def load_install_state(project_root: Path | None = None) -> dict:
    root = project_root or Path.cwd()
    path = root / ".local_ai_install.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except Exception:
        return {}


def build_local_provider(settings: Settings) -> LocalWanVideoProvider | None:
    if not settings.local_video_enabled or not settings.wangp_dir or not settings.wangp_python:
        return None
    cfg = LocalWanConfig(
        wangp_dir=settings.wangp_dir.expanduser().resolve(),
        wangp_python=settings.wangp_python.expanduser().resolve(),
        hf_cache_dir=settings.local_model_cache_dir.expanduser().resolve()
        if settings.local_model_cache_dir
        else None,
        width=settings.local_video_width,
        height=settings.local_video_height,
        frames=settings.local_video_frames,
        steps=settings.local_video_steps,
        timeout_seconds=settings.local_video_generation_timeout,
        max_concurrency=settings.local_video_max_concurrency,
        low_memory_fallback=settings.local_wangp_low_memory_fallback,
    )
    return LocalWanVideoProvider(cfg)


def wangp_runtime_versions(provider: LocalWanVideoProvider) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        commit = subprocess.run(
            ["git", "-C", str(provider.config.wangp_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if commit.returncode == 0:
            out["commit"] = commit.stdout.strip()
    except Exception:
        pass
    code = (
        "import json,sys; import torch; "
        "print(json.dumps({'python':sys.version.split()[0],'torch':torch.__version__,"
        "'torch_cuda':str(torch.version.cuda),'cuda_available':bool(torch.cuda.is_available()),"
        "'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}))"
    )
    try:
        proc = subprocess.run(
            [str(provider.config.wangp_python), "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0:
            out.update({k: str(v) for k, v in json.loads(proc.stdout.strip()).items()})
        else:
            out["runtime_error"] = (proc.stderr or proc.stdout)[-500:]
    except Exception as exc:
        out["runtime_error"] = str(exc)
    return out


def local_model_status(provider: LocalWanVideoProvider) -> tuple[bool, str]:
    definition = provider.model_definition(LOCAL_WAN_MODEL_ID)
    if not definition:
        return False, "WanGP t2v_1.3B model definition missing"
    if provider.model_files_present(LOCAL_WAN_MODEL_ID):
        return True, "Wan 2.1 T2V 1.3B weights found"
    return False, "model definition present; weights not found (rerun setup_local_ai.sh)"
