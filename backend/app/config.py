"""Environment-driven configuration. Secrets live only in env, never in the DB or API responses."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./storage/meetingscribe.db"
    storage_dir: Path = Path("./storage")
    max_upload_mb: int = 500
    retention_days: int = 0  # 0 = keep forever

    # auth: single admin password -> signed httpOnly session cookie. Empty = auth disabled (dev only).
    admin_password: str = ""
    session_secret: str = "dev-insecure-change-me"
    cookie_secure: bool = False

    # transcription
    transcription_engine: str = "faster_whisper"  # faster_whisper | fake
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_model_dir: Path | None = None
    ffmpeg_binary: str = ""
    fake_engine_delay: float = 0.0  # seconds per segment; lets tests observe in-flight progress

    # summarisation
    summary_provider: str = "fake"  # fake | anthropic | openai_compatible
    ai_api_key: str = Field(default="", repr=False)
    ai_model: str = "claude-sonnet-5-5"
    ai_base_url: str = ""  # for openai_compatible (e.g. local Ollama http://localhost:11434/v1)

    # email
    email_backend: str = "smtp"  # smtp | console
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = Field(default="", repr=False)
    smtp_starttls: bool = True
    sender_email: str = ""

    rate_limit_per_minute: int = 120  # general per-client limit on all /api requests
    trusted_proxy_hops: int = 0  # number of reverse proxies in front (Next, Caddy...) that append X-Forwarded-For
    cors_origins: str = ""

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "recordings"

    @property
    def tmp_dir(self) -> Path:
        return self.storage_dir / "tmp"

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.sender_email)

    @property
    def ai_configured(self) -> bool:
        return self.summary_provider == "fake" or bool(self.ai_api_key or self.ai_base_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
