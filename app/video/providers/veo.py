from __future__ import annotations
import asyncio, mimetypes, time
from pathlib import Path
from app.domain.schemas import GeneratedScene, Scene, VideoGenerationSettings
from app.video.timeline import native_aspect_ratio, provider_request_durations


def parse_veo_video(operation):
    response=getattr(operation, "response", None)
    generated=getattr(response, "generated_videos", None) if response else None
    if not generated:
        raise RuntimeError("Veo operation completed without generated video")
    return generated[0].video

class VeoVideoProvider:
    provider_name="veo"
    def __init__(self, client, model: str, poll_interval: float=5.0, timeout_seconds: int=720):
        self.client=client; self.model=model; self.poll_interval=poll_interval; self.timeout_seconds=timeout_seconds

    @staticmethod
    def _sdk_image(path: Path):
        from google.genai import types
        return types.Image.from_file(location=str(path))

    def _one(self, prompt: str, duration: int, settings: VideoGenerationSettings, out: Path, refs: list[Path]):
        from google.genai import types
        kwargs={
            "aspect_ratio":native_aspect_ratio(settings.aspect_ratio),
            "duration_seconds":str(duration),
            "resolution":settings.resolution,
            "number_of_videos":1,
        }
        # Reference images require 8s. Lite does not support reference images per current docs.
        if refs and self.model != "veo-3.1-lite-generate-preview" and duration == 8:
            kwargs["reference_images"]=[types.VideoGenerationReferenceImage(image=self._sdk_image(p),reference_type="asset") for p in refs[:3]]
        config=types.GenerateVideosConfig(**kwargs)
        operation=self.client.models.generate_videos(model=self.model,prompt=prompt,config=config)
        deadline=time.monotonic()+self.timeout_seconds
        while not operation.done:
            if time.monotonic()>=deadline: raise TimeoutError(f"Veo operation timed out after {self.timeout_seconds}s")
            time.sleep(self.poll_interval)
            operation=self.client.operations.get(operation)
        video=parse_veo_video(operation)
        self.client.files.download(file=video)
        out.parent.mkdir(parents=True,exist_ok=True)
        if hasattr(video,"save"):
            video.save(str(out))
        elif getattr(video,"video_bytes",None):
            out.write_bytes(video.video_bytes)
        else: raise RuntimeError("Veo video object cannot be saved by this SDK version")

    async def _concat_parts(self, parts: list[Path], out: Path):
        if len(parts)==1:
            parts[0].replace(out); return
        list_file=out.with_suffix(".concat.txt")
        list_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts),encoding="utf-8")
        proc=await asyncio.create_subprocess_exec("ffmpeg","-y","-f","concat","-safe","0","-i",str(list_file),"-c","copy",str(out),stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
        _,err=await proc.communicate(); list_file.unlink(missing_ok=True)
        if proc.returncode: raise RuntimeError(f"ffmpeg concat Veo chunks failed: {err.decode(errors='replace')[-1000:]}")
        for p in parts: p.unlink(missing_ok=True)

    async def generate_scene(self, scene: Scene, settings: VideoGenerationSettings, output_path: Path, reference_images: list[Path] | None=None) -> GeneratedScene:
        refs=reference_images or []
        durations=provider_request_durations(self.model,scene.target_duration)
        parts=[]
        for i,d in enumerate(durations,1):
            out=output_path if len(durations)==1 else output_path.with_name(f"{output_path.stem}.part{i}.mp4")
            prompt=scene.prompt + f"\nGenerate a single continuous {int(d)} second shot. No dialogue. No narration. No music is required."
            await asyncio.to_thread(self._one,prompt,int(d),settings,out,refs)
            parts.append(out)
        if len(parts)>1: await self._concat_parts(parts,output_path)
        return GeneratedScene(scene_id=scene.id,path=str(output_path),provider=self.provider_name,model=self.model,requested_duration=scene.target_duration)
