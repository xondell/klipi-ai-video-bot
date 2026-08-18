from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable

from app.ai.prompts import CONCEPT_PROMPT, VISUAL_BIBLE_PROMPT, STORYBOARD_PROMPT
from app.domain.schemas import AudioAnalysis, VideoConcept, VisualBible, Storyboard, Scene
from app.video.timeline import plan_scene_boundaries


class ReasoningService:
    def __init__(self, client, model: str, default_thinking="medium"):
        self.client = client
        self.model = model
        self.default_thinking = default_thinking

    def _structured(self, schema, prompt: str, thinking: str):
        interaction = self.client.interactions.create(
            model=self.model,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": schema.model_json_schema(),
            },
            generation_config={"thinking_level": thinking},
            store=False,
        )
        text = getattr(interaction, "output_text", None)
        if not text:
            raise RuntimeError(f"{self.model} returned no structured text output")
        return schema.model_validate_json(text)

    @staticmethod
    def _fallback_concept(analysis: AudioAnalysis, style: str) -> VideoConcept:
        mood = ", ".join(analysis.mood[:3]) or "dynamic"
        genre = analysis.genre or "music"
        return VideoConcept(
            title="Rhythm in Motion",
            one_sentence_concept=(
                f"A {style} visual journey that follows the {genre} track's {mood} mood, "
                "with movement and lighting changing with the musical energy."
            ),
            story=(
                "A recurring central figure moves through one evolving cinematic world. "
                "The environment, camera motion and light intensify at important musical moments, "
                "then resolve into a clear final image."
            ),
            main_subject="A recurring anonymous central figure with a consistent silhouette and wardrobe",
            visual_style=style or analysis.recommended_visual_style or "cinematic",
            world="One coherent cinematic environment that evolves with the music",
            color_palette=["deep blue", "charcoal", "warm amber", "soft white"],
            lighting="Directional cinematic light with intensity synchronized to musical energy",
            camera_language="Smooth tracking, controlled handheld accents, close-ups at emotional peaks",
            editing_language=f"{analysis.recommended_editing_pace or 'medium'} pacing with cuts on structural changes",
            continuity_rules=[
                "Keep the same central figure appearance and wardrobe across scenes",
                "Keep the same core palette and lighting logic",
                "Use one continuous visual world rather than unrelated locations",
                "Escalate motion and contrast around drops, choruses and energy peaks",
            ],
        )

    @staticmethod
    def _fallback_bible(concept: VideoConcept) -> VisualBible:
        return VisualBible(
            concept=concept.one_sentence_concept,
            main_character="Recurring anonymous central figure",
            character_description="Consistent human silhouette, natural proportions, expressive body movement",
            clothing="Minimal dark contemporary outfit, unchanged throughout the video",
            environment=concept.world,
            architecture="Simple cinematic geometry with depth, practical lights and atmospheric layers",
            color_palette=concept.color_palette,
            lighting=concept.lighting,
            lens_language="Mostly 35mm and 50mm cinematic perspective; wider lens for energetic peaks",
            camera_language=concept.camera_language,
            texture="Natural filmic texture, subtle atmosphere, realistic material detail",
            visual_style=concept.visual_style,
            continuity_rules=concept.continuity_rules,
        )

    @staticmethod
    def _section_for(analysis: AudioAnalysis, start: float, end: float):
        mid = (start + end) / 2
        for section in analysis.sections:
            if section.start <= mid <= section.end:
                return section
        return None

    @staticmethod
    def _priority_for(analysis: AudioAnalysis, start: float, end: float, section_type: str, index: int, total: int) -> int:
        if index == 0 or index == total - 1:
            return 95
        kind = (section_type or "").lower()
        if any(k in kind for k in ("chorus", "drop", "climax", "hook")):
            return 95
        if any(start - 0.5 <= t <= end + 0.5 for t in analysis.significant_energy_changes):
            return 90
        if any(k in kind for k in ("bridge", "verse")):
            return 70
        return 55

    def _fallback_storyboard(
        self,
        analysis: AudioAnalysis,
        concept: VideoConcept,
        bible: VisualBible,
        scene_duration: str | float,
    ) -> Storyboard:
        boundaries = plan_scene_boundaries(analysis.duration, scene_duration, analysis.beat_timestamps)
        scenes: list[Scene] = []
        shots = [
            ("wide establishing shot", "eye level", "slow forward dolly", "35mm"),
            ("medium tracking shot", "waist level", "lateral tracking", "50mm"),
            ("close-up", "eye level", "gentle handheld push-in", "50mm"),
            ("low-angle medium-wide shot", "low angle", "slow orbit", "35mm"),
        ]
        total = len(boundaries)
        for i, (start, end) in enumerate(boundaries):
            section = self._section_for(analysis, start, end)
            section_type = section.type if section else "music"
            energy = section.energy if section else 0.5
            shot_type, camera_position, camera_movement, lens = shots[i % len(shots)]
            if energy >= 0.75:
                camera_movement = "energetic controlled tracking with a subtle orbit"
            elif energy <= 0.3:
                camera_movement = "very slow cinematic push-in"
            desc = (
                f"The recurring central figure moves through the established world during the {section_type} section; "
                f"visual intensity follows an energy level of {energy:.2f}."
            )
            prompt = (
                f"{concept.visual_style} music-video shot. {bible.character_description or concept.main_subject}; "
                f"{bible.clothing or 'consistent dark contemporary wardrobe'}. {desc} "
                f"Environment: {bible.environment}. Shot: {shot_type}, camera position {camera_position}, "
                f"{camera_movement}, {lens} lens. Lighting: {bible.lighting}. "
                f"Palette: {', '.join(bible.color_palette)}. Mood: {', '.join(analysis.mood[:3]) or 'cinematic'}. "
                f"Maintain strict continuity with the previous shot. Designed for exactly {end-start:.2f} seconds. "
                "No dialogue. No narration. No music is required. Focus on visual motion. Single continuous shot, no internal cuts."
            )
            scenes.append(
                Scene(
                    id=i + 1,
                    start_time=round(start, 3),
                    end_time=round(end, 3),
                    target_duration=round(end - start, 3),
                    section=section_type,
                    description=desc,
                    subject=bible.character_description or concept.main_subject,
                    action="Moves naturally through the environment in sync with the section energy",
                    environment=bible.environment,
                    shot_type=shot_type,
                    camera_position=camera_position,
                    camera_movement=camera_movement,
                    lens=lens,
                    lighting=bible.lighting,
                    mood=", ".join(analysis.mood[:3]) or "cinematic",
                    transition_in="cut" if i else "fade in",
                    transition_out="fade out" if i == total - 1 else "cut",
                    prompt=prompt,
                    continuity_with_previous=i > 0,
                    local_generation_priority=self._priority_for(analysis, start, end, section_type, i, total),
                )
            )
        return Storyboard(scenes=scenes)

    async def concept(self, analysis: AudioAnalysis, style: str, custom_style: str | None = None) -> VideoConcept:
        chosen_style = custom_style or style
        prompt = f"{CONCEPT_PROMPT}\nSTYLE={chosen_style}\nAUDIO={analysis.model_dump_json()}"
        try:
            return await asyncio.to_thread(self._structured, VideoConcept, prompt, self.default_thinking)
        except Exception:
            return self._fallback_concept(analysis, chosen_style)

    async def visual_bible(self, concept: VideoConcept) -> VisualBible:
        prompt = f"{VISUAL_BIBLE_PROMPT}\nCONCEPT={concept.model_dump_json()}"
        try:
            return await asyncio.to_thread(self._structured, VisualBible, prompt, self.default_thinking)
        except Exception:
            return self._fallback_bible(concept)

    async def storyboard(
        self,
        analysis: AudioAnalysis,
        concept: VideoConcept,
        bible: VisualBible,
        scene_duration: str | float,
    ) -> Storyboard:
        boundaries = plan_scene_boundaries(analysis.duration, scene_duration, analysis.beat_timestamps)
        timeline = [
            {"id": i + 1, "start": round(a, 3), "end": round(b, 3), "duration": round(b - a, 3)}
            for i, (a, b) in enumerate(boundaries)
        ]
        prompt = (
            f"{STORYBOARD_PROMPT}\nAUDIO={analysis.model_dump_json()}\n"
            f"CONCEPT={concept.model_dump_json()}\nVISUAL_BIBLE={bible.model_dump_json()}\n"
            f"TIMELINE={json.dumps(timeline)}"
        )
        try:
            # Medium thinking is materially faster and reduces pressure on the
            # reasoning endpoint while still producing a structured storyboard.
            sb = await asyncio.to_thread(self._structured, Storyboard, prompt, "medium")
            if len(sb.scenes) != len(timeline):
                raise ValueError(f"Storyboard scene count mismatch: expected {len(timeline)}, got {len(sb.scenes)}")
            fixed = []
            for scene, t in zip(sb.scenes, timeline):
                data = scene.model_dump()
                data.update(id=t["id"], start_time=t["start"], end_time=t["end"], target_duration=t["duration"])
                fixed.append(Scene.model_validate(data))
            return Storyboard(scenes=fixed)
        except Exception:
            return self._fallback_storyboard(analysis, concept, bible, scene_duration)

    def _text(self, prompt: str, thinking: str = "low") -> str:
        interaction = self.client.interactions.create(
            model=self.model,
            input=prompt,
            generation_config={"thinking_level": thinking},
            store=False,
        )
        text = getattr(interaction, "output_text", None)
        if not text:
            raise RuntimeError(f"{self.model} returned no text output")
        return text.strip()

    async def professionalize_style(self, user_text: str) -> str:
        prompt = (
            "Turn this user style request into a concise professional visual direction for a music video, in English. "
            f"Preserve intent. Request: {user_text}"
        )
        try:
            return await asyncio.to_thread(self._text, prompt, "low")
        except Exception:
            return user_text.strip() or "cinematic"

    async def rewrite_rejected_prompt(self, prompt: str) -> str:
        q = (
            "Rewrite this video-generation prompt to be safer while preserving visual intent. "
            f"Return only the revised English prompt.\n{prompt}"
        )
        try:
            return await asyncio.to_thread(self._text, q, "medium")
        except Exception:
            return prompt
