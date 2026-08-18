from __future__ import annotations

from collections.abc import Awaitable, Callable

from app.audio.analyzer import AudioAnalyzer
from app.ai.reasoning import ReasoningService
from app.db.repository import Repository
from app.domain.schemas import AudioAnalysis, VideoConcept, VideoGenerationSettings, VisualBible
from app.storage.files import ProjectStorage

ProgressCallback = Callable[[str], Awaitable[None]]


class StoryboardService:
    def __init__(self, repo: Repository, storage: ProjectStorage, audio: AudioAnalyzer, reasoning: ReasoningService):
        self.repo = repo
        self.storage = storage
        self.audio = audio
        self.reasoning = reasoning

    @staticmethod
    async def _progress(cb: ProgressCallback | None, text: str) -> None:
        if cb is not None:
            try:
                await cb(text)
            except Exception:
                pass

    async def analyze_project(self, project_id: str) -> AudioAnalysis:
        p = await self.repo.get_project(project_id)
        if not p or not p.audio_path:
            raise KeyError(project_id)
        await self.repo.update_project(project_id, status="analyzing", error=None)
        from pathlib import Path

        dsp, gemini, final = await self.audio.analyze(Path(p.audio_path))
        self.storage.write_json(project_id, "analysis/dsp.json", dsp)
        self.storage.write_json(project_id, "analysis/gemini.json", gemini)
        self.storage.write_json(project_id, "analysis/final.json", final)
        await self.repo.update_project(
            project_id,
            audio_duration=final.duration,
            analysis=final.model_dump(mode="json"),
            status="analyzed",
            error=None,
        )
        return final

    async def create_storyboard(
        self,
        project_id: str,
        regenerate: bool = False,
        progress_cb: ProgressCallback | None = None,
    ):
        p = await self.repo.get_project(project_id)
        if not p or not p.analysis:
            raise ValueError("Audio must be analyzed first")

        settings = VideoGenerationSettings.model_validate(p.settings or {})
        analysis = AudioAnalysis.model_validate(p.analysis)
        await self.repo.update_project(project_id, status="storyboarding", error=None)

        # Resume at the latest completed reasoning artifact after a transient
        # failure. A deliberate regenerate starts fresh.
        concept = None
        bible = None
        if not regenerate and p.concept:
            try:
                concept = VideoConcept.model_validate(p.concept)
            except Exception:
                concept = None
        if not regenerate and p.visual_bible:
            try:
                bible = VisualBible.model_validate(p.visual_bible)
            except Exception:
                bible = None

        if concept is None:
            await self._progress(progress_cb, "🧠 Building concept…")
            concept = await self.reasoning.concept(analysis, settings.style, settings.custom_style)
            self.storage.write_json(project_id, "storyboard/concept.json", concept)
            await self.repo.update_project(project_id, concept=concept.model_dump(mode="json"))

        if bible is None:
            await self._progress(progress_cb, "🎨 Building Visual Bible…")
            bible = await self.reasoning.visual_bible(concept)
            self.storage.write_json(project_id, "storyboard/visual_bible.json", bible)
            await self.repo.update_project(project_id, visual_bible=bible.model_dump(mode="json"))

        await self._progress(progress_cb, "🎞 Building storyboard…")
        storyboard = await self.reasoning.storyboard(analysis, concept, bible, settings.scene_duration)
        self.storage.write_json(project_id, "storyboard/storyboard.json", storyboard)
        await self.repo.update_project(
            project_id,
            status="storyboard_ready",
            concept=concept.model_dump(mode="json"),
            visual_bible=bible.model_dump(mode="json"),
            storyboard=storyboard.model_dump(mode="json"),
            error=None,
        )
        for scene in storyboard.scenes:
            await self.repo.upsert_scene(
                project_id,
                scene.id,
                scene.prompt,
                status="pending",
                settings={"target_duration": scene.target_duration},
            )
        await self._progress(progress_cb, "✅ Storyboard ready")
        return analysis, concept, bible, storyboard
