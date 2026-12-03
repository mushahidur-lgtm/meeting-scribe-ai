"""Deterministic engine used by tests, CI and demos. Never contacts a model."""

import time
from pathlib import Path

from ...config import get_settings
from .base import ProgressFn, Segment, TranscriptionResult

SCRIPT = [
    ("SPEAKER_00", "We need to review the project timeline before the next release."),
    ("SPEAKER_01", "I agree. The development team should provide an updated estimate by Friday."),
    ("SPEAKER_00", "We decided to move the launch to the first week of March."),
    ("SPEAKER_01", "Alice will update the roadmap. What is the budget impact still unclear?"),
    ("SPEAKER_00", "There is a risk that the vendor integration slips. Let us follow up next week."),
]


class FakeEngine:
    def transcribe(self, audio: Path, language: str | None, progress: ProgressFn) -> TranscriptionResult:
        segs = []
        t = 0.0
        for i, (spk, text) in enumerate(SCRIPT):
            segs.append(Segment(start=t, end=t + 6.0, text=text, speaker=spk, uncertain=(i == 3), confidence=0.55 if i == 3 else 0.93))
            t += 7.0
            time.sleep(get_settings().fake_engine_delay)
            progress((i + 1) / len(SCRIPT))
        return TranscriptionResult(segs, language or "en", t, "fake", diarization="applied")
