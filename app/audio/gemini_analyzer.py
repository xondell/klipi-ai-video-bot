from __future__ import annotations
import asyncio
from pathlib import Path
from app.domain.schemas import GeminiAudioAnalysis

AUDIO_PROMPT = """Analyze this music track for a music-video production pipeline. Return only data matching the schema. Focus on musical meaning and structure, not measurements already supplied by DSP. Identify genre, moods, emotional arc, perceived energy curve, instrumentation, whether vocals are present, a short non-verbatim lyrics summary if intelligible, likely intro/verse/chorus/bridge/drop/climax/outro, recommended visual style and editing pace. Sections must use timestamps in seconds and cover meaningful musical regions. Do not invent exact lyrics."""

class GeminiAudioAnalyzer:
    def __init__(self, client, model: str, thinking_level: str = "medium"):
        self.client=client; self.model=model; self.thinking_level=thinking_level

    def _run(self, path: Path) -> GeminiAudioAnalysis:
        uploaded=self.client.files.upload(file=str(path))
        try:
            interaction=self.client.interactions.create(
                model=self.model,
                input=[
                    {"type":"text","text":AUDIO_PROMPT},
                    {"type":"audio","uri":uploaded.uri,"mime_type":uploaded.mime_type},
                ],
                response_format={
                    "type":"text",
                    "mime_type":"application/json",
                    "schema":GeminiAudioAnalysis.model_json_schema(),
                },
                generation_config={"thinking_level":self.thinking_level},
                store=False,
            )
            text=getattr(interaction,"output_text",None)
            if not text: raise RuntimeError(f"{self.model} returned no audio analysis output")
            return GeminiAudioAnalysis.model_validate_json(text)
        finally:
            try: self.client.files.delete(name=uploaded.name)
            except Exception: pass

    async def analyze(self, path: Path) -> GeminiAudioAnalysis:
        return await asyncio.to_thread(self._run, path)
