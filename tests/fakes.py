from __future__ import annotations
from pathlib import Path
from app.domain.schemas import GeneratedScene

class FakeVideoProvider:
    provider_name = "fake"
    def __init__(self): self.calls = 0
    async def generate_scene(self, scene, settings, output_path: Path, reference_images=None):
        self.calls += 1
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(f"fake-video-{self.calls}".encode())
        return GeneratedScene(scene_id=scene.id, path=str(output_path), provider="fake", model="fake", requested_duration=scene.target_duration)

class FakeImageProvider:
    async def generate_reference(self, prompt: str, out: Path, aspect_ratio: str="16:9") -> Path:
        out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(b"fake-image"); return out
