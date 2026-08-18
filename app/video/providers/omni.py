from __future__ import annotations
import asyncio, base64, mimetypes, time
from pathlib import Path
from app.domain.schemas import GeneratedScene, Scene, VideoGenerationSettings
from app.video.timeline import native_aspect_ratio


def parse_omni_video_output(interaction):
    """Return (inline_data, uri) from a Gemini Omni interaction response."""
    video = getattr(interaction, "output_video", None)
    if video is None:
        raise RuntimeError("Gemini Omni returned no output_video")
    return getattr(video, "data", None), getattr(video, "uri", None)

class GeminiOmniVideoProvider:
    provider_name = "gemini_omni"

    def __init__(self, client, model: str, poll_interval: float = 5.0):
        self.client=client; self.model=model; self.poll_interval=poll_interval

    @staticmethod
    def _image_input(path: Path) -> dict:
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        return {"type":"image", "data":base64.b64encode(path.read_bytes()).decode("ascii"), "mime_type":mime}

    def _generate_sync(self, scene: Scene, settings: VideoGenerationSettings, output_path: Path, refs: list[Path]) -> GeneratedScene:
        prompt = scene.prompt
        # Omni currently accepts timing through natural-language prompting, not a duration parameter.
        prompt += f"\nThe desired final shot length is exactly {scene.target_duration:.2f} seconds."
        inputs=[]
        if refs:
            inputs.extend(self._image_input(p) for p in refs[:6])
            prompt += "\nUse the supplied image(s) only as subject/style references to preserve appearance and visual continuity. Do not treat them as literal first frames."
        inputs.append({"type":"text", "text":prompt})
        interaction = self.client.interactions.create(
            model=self.model,
            input=inputs if refs else prompt,
            response_format={"type":"video", "delivery":"uri", "aspect_ratio":native_aspect_ratio(settings.aspect_ratio)},
            generation_config={"video_config":{"task":"reference_to_video" if refs else "text_to_video"}},
            background=False,
            store=False,
            stream=False,
        )
        video = getattr(interaction, "output_video", None)
        data, uri = parse_omni_video_output(interaction)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if data:
            if isinstance(data,str): data=base64.b64decode(data)
            output_path.write_bytes(data)
        elif uri:
            file_id = uri.split("files/")[-1].split(":")[0].split("?")[0].split("/")[0]
            deadline=time.monotonic()+900
            while True:
                f_info=self.client.files.get(name=f"files/{file_id}")
                state=getattr(getattr(f_info,"state",None),"name",str(getattr(f_info,"state",""))).upper()
                if state == "ACTIVE": break
                if state == "FAILED": raise RuntimeError("Gemini Omni generated file processing failed")
                if time.monotonic()>=deadline: raise TimeoutError("Gemini Omni URI processing timed out")
                time.sleep(self.poll_interval)
            blob=self.client.files.download(file=uri)
            if isinstance(blob,(bytes,bytearray)): output_path.write_bytes(bytes(blob))
            else:
                # Some SDK versions return a download helper; save if available.
                if hasattr(blob,"save"): blob.save(str(output_path))
                else: raise RuntimeError("Unsupported Omni file download response")
        else: raise RuntimeError("Gemini Omni output_video contained neither data nor uri")
        return GeneratedScene(scene_id=scene.id,path=str(output_path),provider=self.provider_name,model=self.model,requested_duration=scene.target_duration)

    async def generate_scene(self, scene: Scene, settings: VideoGenerationSettings, output_path: Path, reference_images: list[Path] | None=None) -> GeneratedScene:
        return await asyncio.to_thread(self._generate_sync, scene, settings, output_path, reference_images or [])
