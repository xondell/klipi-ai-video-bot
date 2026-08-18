from __future__ import annotations
import asyncio, base64
from pathlib import Path

class GoogleImageProvider:
    def __init__(self, client, model: str): self.client=client; self.model=model

    def _generate(self, prompt: str, out: Path, aspect_ratio: str="16:9") -> Path:
        interaction=self.client.interactions.create(
            model=self.model,
            input=prompt,
            response_format={"type":"image","aspect_ratio":aspect_ratio,"image_size":"1K"},
            store=False,
        )
        image=getattr(interaction,"output_image",None)
        if image is None: raise RuntimeError("Image model returned no output_image")
        data=getattr(image,"data",None); uri=getattr(image,"uri",None)
        if isinstance(data,str): data=base64.b64decode(data)
        if not data and uri:
            data=self.client.files.download(file=uri)
        if not isinstance(data,(bytes,bytearray)):
            raise RuntimeError("Image model output contained neither inline bytes nor a downloadable URI")
        out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(bytes(data)); return out

    async def generate_reference(self, prompt: str, out: Path, aspect_ratio: str="16:9") -> Path:
        return await asyncio.to_thread(self._generate, prompt, out, aspect_ratio)
