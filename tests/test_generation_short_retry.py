from pathlib import Path
import pytest
from app.domain.schemas import Scene, VideoGenerationSettings
from app.services.generation_service import GenerationService
from app.storage.cache import SceneCache
from app.storage.files import ProjectStorage
from tests.fakes import FakeImageProvider, FakeVideoProvider

class Repo:
    def __init__(self): self.rows=[]
    async def get_scene(self, project_id, scene_id): return None
    async def upsert_scene(self, *args, **kwargs): self.rows.append((args,kwargs))

class FFmpeg:
    fps=24
    def __init__(self): self.probes=iter([2.0,4.0])
    async def probe_duration(self, path): return next(self.probes)
    async def normalize_scene(self, src, dst, *args): dst.parent.mkdir(parents=True,exist_ok=True); dst.write_bytes(src.read_bytes()); return dst

class Reasoning:
    async def rewrite_rejected_prompt(self, prompt): return prompt

@pytest.mark.asyncio
async def test_materially_short_video_retries_once(tmp_path: Path):
    storage=ProjectStorage(tmp_path/"data")
    pid="00000000-0000-4000-8000-000000000001"; storage.init_project(pid)
    provider=FakeVideoProvider(); ffmpeg=FFmpeg()
    service=GenerationService(client=None,repo=Repo(),storage=storage,cache=SceneCache(tmp_path/"cache"),image_provider=FakeImageProvider(),reasoning=Reasoning(),ffmpeg=ffmpeg,max_parallel=1,retries=1)
    service.provider=lambda model: provider
    scene=Scene(id=1,start_time=0,end_time=4,target_duration=4,section="verse",description="d",subject="s",action="a",environment="e",shot_type="wide",camera_position="eye",camera_movement="dolly",lens="35mm",lighting="soft",mood="calm",prompt="A cinematic shot")
    out=await service._one_scene(pid,scene,VideoGenerationSettings(),[])
    assert provider.calls == 2
    assert out.exists()
