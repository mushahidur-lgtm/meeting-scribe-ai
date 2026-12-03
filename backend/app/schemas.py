import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")


class MeetingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    original_filename: str
    recording_duration: float | None
    meeting_date: datetime | None
    description: str | None
    language: str | None
    processing_status: str
    progress: float
    status_detail: str | None
    attendees: list[str]
    created_at: datetime
    updated_at: datetime
    has_transcript: bool = False
    has_summary: bool = False


class MeetingPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    meeting_date: datetime | None = None
    description: str | None = Field(default=None, max_length=5000)
    attendees: list[str] | None = Field(default=None, max_length=100)

    @field_validator("attendees")
    @classmethod
    def _clean(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else [a.strip()[:100] for a in v if a.strip()]


class Segment(BaseModel):
    id: int
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    text: str = Field(max_length=10000)
    speaker: str | None = None
    uncertain: bool = False
    confidence: float | None = None


class TranscriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    meeting_id: str
    full_text: str
    segments: list[Segment]
    speakers: dict[str, str]
    language: str | None
    diarization: str
    model_name: str | None
    edited: bool


class TranscriptIn(BaseModel):
    segments: list[Segment] = Field(max_length=20000)
    speakers: dict[str, str] = Field(default_factory=dict)

    @field_validator("speakers")
    @classmethod
    def _names(cls, v: dict[str, str]) -> dict[str, str]:
        return {k: n.strip()[:80] or k for k, n in v.items()}


class ActionItemIO(BaseModel):
    task: str = Field(max_length=1000)
    assignee: str = Field(default="Not specified", max_length=200)
    deadline: str = Field(default="Not specified", max_length=200)
    status: str = Field(default="Open", max_length=40)


class SummaryIO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    format: str = "detailed"
    overview: str = Field(default="", max_length=20000)
    executive_summary: str = Field(default="", max_length=20000)
    detailed_summary: str = Field(default="", max_length=50000)
    discussion_points: list[str] = Field(default_factory=list, max_length=200)
    decisions: list[str] = Field(default_factory=list, max_length=200)
    action_items: list[ActionItemIO] = Field(default_factory=list, max_length=200)
    open_questions: list[str] = Field(default_factory=list, max_length=200)
    risks: list[str] = Field(default_factory=list, max_length=200)
    next_steps: list[str] = Field(default_factory=list, max_length=200)
    provider: str | None = None


class SummarizeIn(BaseModel):
    format: str = Field(default="detailed", pattern="^(executive|detailed|brief|actions)$")


class EmailIn(BaseModel):
    to: list[str] = Field(min_length=1, max_length=20)
    cc: list[str] = Field(default_factory=list, max_length=20)
    subject: str = Field(min_length=1, max_length=300)
    body: str = Field(max_length=10000)
    attach_transcript: bool = True
    attach_notes: bool = True

    @field_validator("to", "cc")
    @classmethod
    def _valid(cls, v: list[str]) -> list[str]:
        out = list(dict.fromkeys(a.strip() for a in v if a.strip()))
        bad = [a for a in out if not EMAIL_RE.match(a) or "\n" in a or "\r" in a]
        if bad:
            raise ValueError(f"Invalid email address: {bad[0]}")
        return out

    @model_validator(mode="after")
    def _need_recipient(self) -> "EmailIn":
        if not self.to:
            raise ValueError("Enter at least one recipient.")
        return self

    @field_validator("subject")
    @classmethod
    def _subject(cls, v: str) -> str:
        if "\n" in v or "\r" in v:
            raise ValueError("Subject must be a single line")
        return v


class EmailLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    recipient: str
    subject: str
    sent_at: datetime
    delivery_status: str
    error: str | None
