from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DOR"
    environment: str = "development"
    debug: bool = True
    secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24 * 3
    session_max_minutes: int = 60 * 24 * 3
    reset_token_minutes: int = 30

    database_url: str = "postgresql+psycopg://dor:dor@localhost:5432/dor"
    auto_create_tables: bool = False

    public_api_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    storage_backend: str = "local"
    local_storage_dir: str = "/tmp/dor_media"
    s3_endpoint_url: str | None = None
    s3_public_endpoint_url: str | None = None
    s3_region: str = "ap-south-1"
    s3_bucket: str = "dor-media"
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    media_signing_secret: str | None = None
    media_url_ttl_seconds: int = 3600
    max_upload_mb: int = 50

    sarvam_api_key: str | None = None
    sarvam_base_url: str = "https://api.sarvam.ai"
    sarvam_chat_model: str = "sarvam-105b"
    sarvam_chat_fast_model: str = "sarvam-105b-conversations"
    sarvam_story_model: str = "glm5.3-flash"
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "shubh"
    sarvam_translate_model: str = "mayura:v1"
    sarvam_timeout_seconds: float = 120.0
    sarvam_max_retries: int = 3

    mood_current_ttl_hours: int = 18
    mood_reminder_windows: str = "08:00-10:00,13:00-15:00,19:00-21:00"
    enable_scheduler: bool = False
    enable_inline_jobs: bool = True
    scheduler_interval_seconds: int = 900
    video_worker_interval_seconds: int = 5

    ffmpeg_binary: str | None = None
    # Optional external media providers for storybook reels. When unset, DOR uses
    # its built-in hand-painted illustration engine and FFmpeg animation.
    image_api_base_url: str | None = None
    image_api_key: str | None = None
    image_model: str | None = None
    image_size: str = "1024x1536"
    image_timeout_seconds: float = 120.0
    replicate_api_token: str | None = None
    replicate_video_version: str | None = None
    replicate_video_image_key: str = "image"
    replicate_video_prompt_key: str = "prompt"
    replicate_video_extra_input_json: str | None = None
    video_timeout_seconds: float = 600.0
    video_width: int = 1080
    video_height: int = 1920
    video_fps: int = 30
    video_min_seconds: int = 15
    video_max_seconds: int = 30

    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 240
    auth_rate_limit_per_minute: int = 30

    reset_token_echo: bool = False

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "DOR <no-reply@dor.family>"
    smtp_starttls: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def signing_secret(self) -> str:
        return self.media_signing_secret or self.secret_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
