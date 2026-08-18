from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field, model_validator

class AudioSection(BaseModel):
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    type: str = "section"
    energy: float = Field(default=0.5, ge=0, le=1)
    description: str = ""

    @model_validator(mode="after")
    def validate_times(self):
        if self.end <= self.start:
            raise ValueError("section end must be greater than start")
        return self

class DSPAnalysis(BaseModel):
    duration: float = Field(gt=0)
    sample_rate: int | None = None
    format_name: str | None = None
    bpm: float | None = None
    beat_timestamps: list[float] = Field(default_factory=list)
    onset_timestamps: list[float] = Field(default_factory=list)
    rms_energy: list[float] = Field(default_factory=list)
    energy_times: list[float] = Field(default_factory=list)
    significant_energy_changes: list[float] = Field(default_factory=list)
    silent_parts: list[tuple[float, float]] = Field(default_factory=list)
    approximate_sections: list[AudioSection] = Field(default_factory=list)

class GeminiAudioAnalysis(BaseModel):
    genre: str = "unknown"
    mood: list[str] = Field(default_factory=list)
    emotional_arc: str = ""
    energy_curve: str = ""
    instrumentation: list[str] = Field(default_factory=list)
    vocals_present: bool = False
    lyrics_summary_if_understood: str | None = None
    intro: str | None = None
    verse: str | None = None
    chorus: str | None = None
    bridge: str | None = None
    drop: str | None = None
    climax: str | None = None
    outro: str | None = None
    recommended_visual_style: str = "cinematic"
    recommended_editing_pace: str = "medium"
    sections: list[AudioSection] = Field(default_factory=list)

class AudioAnalysis(BaseModel):
    duration: float
    bpm: float | None = None
    sample_rate: int | None = None
    format_name: str | None = None
    genre: str
    mood: list[str]
    emotional_arc: str
    energy_curve: str = ""
    instrumentation: list[str] = Field(default_factory=list)
    vocals_present: bool = False
    lyrics_summary_if_understood: str | None = None
    recommended_visual_style: str
    recommended_editing_pace: str
    beat_timestamps: list[float] = Field(default_factory=list)
    onset_timestamps: list[float] = Field(default_factory=list)
    significant_energy_changes: list[float] = Field(default_factory=list)
    silent_parts: list[tuple[float, float]] = Field(default_factory=list)
    sections: list[AudioSection] = Field(default_factory=list)

class VideoConcept(BaseModel):
    title: str
    one_sentence_concept: str
    story: str
    main_subject: str
    visual_style: str
    world: str
    color_palette: list[str]
    lighting: str
    camera_language: str
    editing_language: str
    continuity_rules: list[str]

class VisualBible(BaseModel):
    concept: str
    main_character: str | None = None
    character_description: str | None = None
    clothing: str | None = None
    environment: str
    architecture: str | None = None
    color_palette: list[str]
    lighting: str
    lens_language: str
    camera_language: str
    texture: str
    visual_style: str
    continuity_rules: list[str]

class Scene(BaseModel):
    id: int = Field(ge=1)
    start_time: float = Field(ge=0)
    end_time: float = Field(gt=0)
    target_duration: float = Field(gt=0)
    section: str
    description: str
    subject: str
    action: str
    environment: str
    shot_type: str
    camera_position: str
    camera_movement: str
    lens: str
    lighting: str
    mood: str
    transition_in: str = "cut"
    transition_out: str = "cut"
    prompt: str
    continuity_with_previous: bool = True
    reference_images: list[str] = Field(default_factory=list)
    # AI-assigned importance for Local Economy. It does not alter the timeline; it
    # only decides which intervals deserve unique Wan generations.
    local_generation_priority: int = Field(default=50, ge=0, le=100)
    status: str = "pending"

    @model_validator(mode="after")
    def validate_duration(self):
        if self.end_time <= self.start_time:
            raise ValueError("scene end must be greater than start")
        if abs((self.end_time - self.start_time) - self.target_duration) > 0.08:
            self.target_duration = self.end_time - self.start_time
        return self

class Storyboard(BaseModel):
    scenes: list[Scene]

class VideoGenerationSettings(BaseModel):
    scene_duration: str | float = "auto"
    aspect_ratio: Literal["16:9", "9:16", "1:1", "4:5"] = "16:9"
    resolution: str = "720p"
    video_model: str = "gemini-omni-flash-preview"
    generation_mode: Literal["economy", "standard", "full_ai", "local_economy", "local_free"] = "standard"
    style: str = "cinematic"
    custom_style: str | None = None

class GeneratedScene(BaseModel):
    scene_id: int
    path: str
    provider: str
    model: str
    requested_duration: float
    generated_duration: float | None = None
    cache_key: str | None = None

class ProjectManifest(BaseModel):
    project_id: str
    telegram_user_id: int
    audio_filename: str
    audio_path: str
    status: str
    settings: VideoGenerationSettings = Field(default_factory=VideoGenerationSettings)
    analysis_path: str | None = None
    concept_path: str | None = None
    visual_bible_path: str | None = None
    storyboard_path: str | None = None
    output_path: str | None = None
