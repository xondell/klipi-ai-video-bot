from __future__ import annotations

from pathlib import Path

from app.audio.dsp import analyze_dsp
from app.audio.gemini_analyzer import GeminiAudioAnalyzer
from app.domain.schemas import AudioAnalysis, AudioSection, DSPAnalysis, GeminiAudioAnalysis


class AudioAnalyzer:
    def __init__(self, gemini: GeminiAudioAnalyzer):
        self.gemini = gemini

    @staticmethod
    def merge(dsp: DSPAnalysis, ai: GeminiAudioAnalysis) -> AudioAnalysis:
        sections = ai.sections or dsp.approximate_sections
        return AudioAnalysis(
            duration=dsp.duration,
            bpm=dsp.bpm,
            sample_rate=dsp.sample_rate,
            format_name=dsp.format_name,
            genre=ai.genre,
            mood=ai.mood,
            emotional_arc=ai.emotional_arc,
            energy_curve=ai.energy_curve,
            instrumentation=ai.instrumentation,
            vocals_present=ai.vocals_present,
            lyrics_summary_if_understood=ai.lyrics_summary_if_understood,
            recommended_visual_style=ai.recommended_visual_style,
            recommended_editing_pace=ai.recommended_editing_pace,
            beat_timestamps=dsp.beat_timestamps,
            onset_timestamps=dsp.onset_timestamps,
            significant_energy_changes=dsp.significant_energy_changes,
            silent_parts=dsp.silent_parts,
            sections=sections,
        )

    @staticmethod
    def fallback_from_dsp(dsp: DSPAnalysis) -> GeminiAudioAnalysis:
        """Create a usable local-only analysis when Gemini is temporarily down."""
        sections = list(dsp.approximate_sections)
        if not sections:
            sections = [
                AudioSection(
                    start=0.0,
                    end=max(0.01, dsp.duration),
                    type="track",
                    energy=0.5,
                    description="DSP-derived full-track section",
                )
            ]
        pace = "fast" if (dsp.bpm or 0) >= 125 else "slow" if (dsp.bpm or 999) < 80 else "medium"
        return GeminiAudioAnalysis(
            genre="unknown",
            mood=["dynamic"],
            emotional_arc="Follow the track energy and structural changes detected locally.",
            energy_curve="Derived from local DSP because Gemini analysis was unavailable.",
            instrumentation=[],
            vocals_present=False,
            lyrics_summary_if_understood=None,
            recommended_visual_style="cinematic",
            recommended_editing_pace=pace,
            sections=sections,
        )

    async def analyze(self, path: Path):
        dsp = await analyze_dsp(path)
        try:
            ai = await self.gemini.analyze(path)
        except Exception:
            # The local Wan path must remain usable during Gemini overloads.
            # The raw exception is intentionally not fatal here; later reasoning
            # also has deterministic fallbacks.
            ai = self.fallback_from_dsp(dsp)
        return dsp, ai, self.merge(dsp, ai)
