from enum import StrEnum

class ProjectStatus(StrEnum):
    CREATED = "created"
    ANALYZING = "analyzing"
    STORYBOARD_READY = "storyboard_ready"
    QUEUED = "queued"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class SceneStatus(StrEnum):
    PENDING = "pending"
    GENERATING = "generating"
    GENERATED = "generated"
    FAILED = "failed"
    ASSEMBLED = "assembled"

class GenerationMode(StrEnum):
    ECONOMY = "economy"
    STANDARD = "standard"
    FULL_AI = "full_ai"
