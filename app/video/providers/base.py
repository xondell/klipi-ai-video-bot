from __future__ import annotations
from pathlib import Path
from typing import Protocol
from app.domain.schemas import GeneratedScene, Scene, VideoGenerationSettings

class VideoProvider(Protocol):
    async def generate_scene(
        self,
        scene: Scene,
        settings: VideoGenerationSettings,
        output_path: Path,
        reference_images: list[Path] | None = None,
    ) -> GeneratedScene: ...
