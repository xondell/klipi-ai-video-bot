import asyncio

from app.ai.reasoning import ReasoningService
from app.audio.analyzer import AudioAnalyzer
from app.domain.schemas import AudioAnalysis, DSPAnalysis


class BrokenInteractions:
    def create(self, **kwargs):
        raise RuntimeError("500 INTERNAL: model is currently experiencing high demand")


class BrokenClient:
    interactions = BrokenInteractions()


def analysis():
    return AudioAnalysis(
        duration=6.0,
        bpm=120.0,
        sample_rate=44100,
        format_name="ogg",
        genre="electronic",
        mood=["energetic"],
        emotional_arc="build then release",
        recommended_visual_style="cinematic",
        recommended_editing_pace="medium",
        beat_timestamps=[0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
        significant_energy_changes=[3.0],
        sections=[],
    )


def test_reasoning_falls_back_when_gemini_returns_500():
    svc = ReasoningService(BrokenClient(), "gemini-test")

    async def run():
        a = analysis()
        concept = await svc.concept(a, "cinematic")
        bible = await svc.visual_bible(concept)
        sb = await svc.storyboard(a, concept, bible, 2.0)
        assert concept.one_sentence_concept
        assert bible.environment
        assert len(sb.scenes) == 3
        assert all(scene.prompt for scene in sb.scenes)

    asyncio.run(run())


def test_dsp_fallback_is_usable():
    dsp = DSPAnalysis(duration=1.0, bpm=90.0, sample_rate=48000, format_name="ogg")
    ai = AudioAnalyzer.fallback_from_dsp(dsp)
    assert ai.genre == "unknown"
    assert ai.sections
    assert ai.recommended_visual_style == "cinematic"
