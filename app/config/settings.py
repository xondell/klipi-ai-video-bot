from __future__ import annotations

from pathlib import Path
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config.models import (
    DEFAULT_ASPECT_RATIO, DEFAULT_GENERATION_MODE, DEFAULT_IMAGE_MODEL,
    DEFAULT_REASONING_MODEL, DEFAULT_STYLE, DEFAULT_VIDEO_MODEL,
    DEFAULT_VIDEO_RESOLUTION, GEMINI_THINKING_LEVEL,
)

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    telegram_bot_token: str | None = Field(default=None, alias="TELEGRAM_BOT_TOKEN")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    google_ai_api_key: str | None = Field(default=None, alias="GOOGLE_AI_API_KEY")

    data_dir: Path = Field(default=Path("./data"), alias="DATA_DIR")
    database_url: str = Field(default="sqlite+aiosqlite:///./data/app.db", alias="DATABASE_URL")

    max_parallel_video_generations: int = Field(default=2, alias="MAX_PARALLEL_VIDEO_GENERATIONS", ge=1, le=8)
    max_video_retries: int = Field(default=3, alias="MAX_VIDEO_RETRIES", ge=1, le=8)
    google_poll_interval_seconds: float = Field(default=5.0, alias="GOOGLE_POLL_INTERVAL_SECONDS", ge=1.0)
    veo_timeout_seconds: int = Field(default=720, alias="VEO_TIMEOUT_SECONDS", ge=60)
    max_audio_mb: int = Field(default=100, alias="MAX_AUDIO_MB", ge=1)
    telegram_max_upload_mb: int = Field(default=49, alias="TELEGRAM_MAX_UPLOAD_MB", ge=1)

    local_video_enabled: bool = Field(default=False, alias="LOCAL_VIDEO_ENABLED")
    local_video_provider: str = Field(default="wangp", alias="LOCAL_VIDEO_PROVIDER")
    local_wan_i2v_enabled: bool = Field(default=False, alias="LOCAL_WAN_I2V_ENABLED")
    local_video_model: str = Field(default="wan21_t2v_1_3b", alias="LOCAL_VIDEO_MODEL")
    wangp_dir: Path | None = Field(default=None, alias="WANGP_DIR")
    wangp_python: Path | None = Field(default=None, alias="WANGP_PYTHON")
    local_model_cache_dir: Path | None = Field(default=None, alias="LOCAL_MODEL_CACHE_DIR")
    local_video_max_concurrency: int = Field(default=1, alias="LOCAL_VIDEO_MAX_CONCURRENCY", ge=1, le=1)
    local_video_width: int = Field(default=832, alias="LOCAL_VIDEO_WIDTH", ge=256)
    local_video_height: int = Field(default=480, alias="LOCAL_VIDEO_HEIGHT", ge=256)
    local_video_frames: int = Field(default=49, alias="LOCAL_VIDEO_FRAMES", ge=9)
    local_video_steps: int = Field(default=20, alias="LOCAL_VIDEO_STEPS", ge=1)
    local_video_generation_timeout: int = Field(default=3600, alias="LOCAL_VIDEO_GENERATION_TIMEOUT", ge=60)
    local_wangp_low_memory_fallback: bool = Field(default=False, alias="LOCAL_WANGP_LOW_MEMORY_FALLBACK")
    default_video_provider: str = Field(default="cloud", alias="DEFAULT_VIDEO_PROVIDER")

    default_reasoning_model: str = Field(default=DEFAULT_REASONING_MODEL, alias="DEFAULT_REASONING_MODEL")
    default_video_model: str = Field(default=DEFAULT_VIDEO_MODEL, alias="DEFAULT_VIDEO_MODEL")
    default_image_model: str = Field(default=DEFAULT_IMAGE_MODEL, alias="DEFAULT_IMAGE_MODEL")
    gemini_thinking_level: str = Field(default=GEMINI_THINKING_LEVEL, alias="GEMINI_THINKING_LEVEL")
    default_aspect_ratio: str = Field(default=DEFAULT_ASPECT_RATIO, alias="DEFAULT_ASPECT_RATIO")
    default_video_resolution: str = Field(default=DEFAULT_VIDEO_RESOLUTION, alias="DEFAULT_VIDEO_RESOLUTION")
    default_generation_mode: str = Field(default=DEFAULT_GENERATION_MODE, alias="DEFAULT_GENERATION_MODE")
    default_style: str = Field(default=DEFAULT_STYLE, alias="DEFAULT_STYLE")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @model_validator(mode="after")
    def validate_and_alias(self):
        if not self.gemini_api_key and self.google_ai_api_key:
            self.gemini_api_key = self.google_ai_api_key
        if self.local_video_width % 16 or self.local_video_height % 16:
            raise ValueError("LOCAL_VIDEO_WIDTH/HEIGHT must be divisible by 16 for WanGP")
        if (self.local_video_frames - 1) % 4:
            raise ValueError("LOCAL_VIDEO_FRAMES must follow Wan video length 4n+1 (for example 25 or 49)")
        return self

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "projects").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "cache").mkdir(parents=True, exist_ok=True)

    def validate_runtime_secrets(self) -> list[str]:
        missing = []
        if not self.telegram_bot_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.gemini_api_key:
            missing.append("GEMINI_API_KEY (or GOOGLE_AI_API_KEY)")
        return missing

settings = Settings()
