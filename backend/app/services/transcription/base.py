from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class Segment:
    start: float
    end: float
    text: str
    speaker: str | None = None
    uncertain: bool = False
    confidence: float | None = None  # transcription confidence (0..1), NOT speaker confidence


@dataclass
class TranscriptionResult:
    segments: list[Segment]
    language: str | None
    duration: float
    model: str
    diarization: str = "unavailable"  # unavailable | applied
    extra: dict = field(default_factory=dict)


ProgressFn = Callable[[float], None]


class TranscriptionEngine(Protocol):
    def transcribe(self, audio: Path, language: str | None, progress: ProgressFn) -> TranscriptionResult: ...
