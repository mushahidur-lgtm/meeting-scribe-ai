"""User-editable, non-secret preferences stored in the DB; env provides defaults and hard caps."""

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AppSetting

WHISPER_MODELS = ["tiny", "base", "small", "medium", "large-v3"]


class Prefs(BaseModel):
    summary_format: str = Field(default="detailed", pattern="^(executive|detailed|brief|actions)$")
    language: str = Field(default="auto", max_length=8)
    whisper_model: str = "base"
    max_upload_mb: int = Field(default=500, ge=1, le=10000)
    retention_days: int = Field(default=0, ge=0, le=3650)
    dark_mode: bool = False
    email_signature: str = Field(default="", max_length=500)


def load(db: Session) -> Prefs:
    s = get_settings()
    row = db.get(AppSetting, "prefs")
    base = Prefs(whisper_model=s.whisper_model, max_upload_mb=s.max_upload_mb, retention_days=s.retention_days)
    if row:
        base = base.model_copy(update=row.value)
    # env value is a hard ceiling for uploads
    base.max_upload_mb = min(base.max_upload_mb, s.max_upload_mb)
    return base


def save(db: Session, prefs: Prefs) -> Prefs:
    if prefs.whisper_model not in WHISPER_MODELS:
        raise ValueError("Unknown transcription model")
    row = db.get(AppSetting, "prefs") or AppSetting(key="prefs", value={})
    row.value = prefs.model_dump()
    db.add(row)
    db.commit()
    return load(db)
