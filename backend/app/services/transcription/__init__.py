from ...config import get_settings
from .base import Segment, TranscriptionEngine, TranscriptionResult

__all__ = ["Segment", "TranscriptionEngine", "TranscriptionResult", "get_engine"]


def get_engine(model_name: str | None = None) -> TranscriptionEngine:
    s = get_settings()
    if s.transcription_engine == "fake":
        from .fake import FakeEngine

        return FakeEngine()
    from .whisper import WhisperEngine

    return WhisperEngine(model_name)
