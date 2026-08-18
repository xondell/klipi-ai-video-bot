from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config.models import LOCAL_WAN_MODEL
from app.domain.schemas import Scene, VideoGenerationSettings
from app.services.generation_service import GenerationService
from app.storage.cache import SceneCache


def _scene() -> Scene:
    return Scene(
        id=1,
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


def test_local_cache(tmp_path: Path):
    cache = SceneCache(tmp_path)
    base = dict(
        provider="local_wan",
        model="wan21_t2v_1_3b",
        prompt="x",
        reference_hashes=[],
        aspect_ratio="16:9",
        duration=2,
        resolution="720p",
    )
    a = cache.key(**base, extras={"frames": 49, "steps": 20, "width": 832, "height": 480, "seed": -1})
    b = cache.key(**base, extras={"frames": 25, "steps": 20, "width": 832, "height": 480, "seed": -1})
    assert a != b
    src = tmp_path / "src.mp4"
    src.write_bytes(b"local-video")
    cache.put(a, src)
    restored = tmp_path / "restored.mp4"
    assert cache.get(a, restored)
    assert restored.read_bytes() == b"local-video"


@pytest.mark.asyncio
async def test_local_resume(tmp_path: Path):
    project_id = "project-1"
    normalized = tmp_path / "projects" / project_id / "scenes" / "normalized" / "scene_001.mp4"
    normalized.parent.mkdir(parents=True)
    normalized.write_bytes(b"already-generated")

    scene = _scene()
    settings = VideoGenerationSettings(video_model=LOCAL_WAN_MODEL, generation_mode="local_economy")
    cache = SceneCache(tmp_path / "cache")
    local_provider = SimpleNamespace(
        config=SimpleNamespace(width=832, height=480, frames=49, steps=20, low_memory_fallback=False)
    )

    service = object.__new__(GenerationService)
    service.cache = cache
    service.local_provider = local_provider
    service.storage = SimpleNamespace(project_dir=lambda pid: tmp_path / "projects" / pid)

    provider_name, extras = service._cache_parts(settings)
    key = cache.key(
        provider=provider_name,
        model=settings.video_model,
        prompt=scene.prompt,
        reference_hashes=[],
        aspect_ratio=settings.aspect_ratio,
        duration=scene.target_duration,
        resolution=settings.resolution,
        extras=extras,
    )

    class Repo:
        async def get_scene(self, pid, scene_id):
            assert pid == project_id and scene_id == 1
            return SimpleNamespace(
                status="generated",
                cache_key=key,
                normalized_path=str(normalized),
            )

        async def upsert_scene(self, *args, **kwargs):  # pragma: no cover - must not be reached
            raise AssertionError("resume path attempted to regenerate/update an already valid local scene")

    service.repo = Repo()
    reused = await service._one_scene(project_id, scene, settings, [], force=False)
    assert reused == normalized
    assert reused.read_bytes() == b"already-generated"


def test_local_economy_selection_is_stable():
    selected = GenerationService._local_economy_indices(60, 20)
    assert selected == GenerationService._local_economy_indices(60, 20)
    assert len(selected) == 20 and 0 in selected and 59 in selected


def test_local_economy_prefers_ai_priority_and_keeps_edges():
    priorities = [5] * 30
    priorities[4] = 100
    priorities[11] = 99
    priorities[22] = 98
    selected = GenerationService._local_economy_indices(30, 20, priorities)
    assert len(selected) == 20
    assert {0, 29, 4, 11, 22}.issubset(selected)
