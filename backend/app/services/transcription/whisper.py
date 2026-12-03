"""Faster-Whisper engine (self-hosted, CPU int8 baseline, GPU optional via env)."""

import math
from pathlib import Path

from ...config import get_settings
from .base import ProgressFn, Segment, TranscriptionResult

# Thresholds for flagging low-confidence transcription segments (not speaker confidence).
LOW_LOGPROB = -1.0
HIGH_NO_SPEECH = 0.6

_model_cache: dict[tuple, object] = {}


def _load(model_name: str, device: str, compute: str, download_root: str | None):
    key = (model_name, device, compute)
    if key not in _model_cache:
        from faster_whisper import WhisperModel

        _model_cache[key] = WhisperModel(model_name, device=device, compute_type=compute, download_root=download_root)
    return _model_cache[key]


class WhisperEngine:
    def __init__(self, model_name: str | None = None):
        self.s = get_settings()
        self.model_name = model_name or self.s.whisper_model

    def transcribe(self, audio: Path, language: str | None, progress: ProgressFn) -> TranscriptionResult:
        model = _load(
            self.model_name,
            self.s.whisper_device,
            self.s.whisper_compute_type,
            str(self.s.whisper_model_dir) if self.s.whisper_model_dir else None,
        )
        lang = None if not language or language == "auto" else language
        raw, info = model.transcribe(str(audio), language=lang, vad_filter=True, beam_size=5)  # type: ignore[attr-defined]
        segments: list[Segment] = []
        total = max(info.duration, 0.001)
        for seg in raw:  # generator: decoding happens lazily here
            text = seg.text.strip()
            if not text:
                continue
            conf = math.exp(seg.avg_logprob) if seg.avg_logprob is not None else None
            uncertain = (seg.avg_logprob is not None and seg.avg_logprob < LOW_LOGPROB) or (seg.no_speech_prob or 0) > HIGH_NO_SPEECH
            segments.append(Segment(seg.start, seg.end, text, None, uncertain, conf))
            progress(min(seg.end / total, 1.0))
        return TranscriptionResult(segments, info.language, info.duration, self.model_name)
