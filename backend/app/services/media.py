"""Upload validation (magic bytes), probing and audio extraction."""

import re
import shutil
import subprocess
from pathlib import Path

from ..config import get_settings

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".mp3", ".wav", ".m4a", ".webm"}


class MediaError(Exception):
    """Raised for invalid/corrupt media. Message is safe to show to users."""


def safe_filename(name: str) -> str:
    """Strip any path components and unsafe characters from a client-supplied name."""
    name = name.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w.\- ]", "_", name, flags=re.UNICODE).strip(" .")
    return (name or "recording")[:150]


def sniff_kind(header: bytes) -> str | None:
    """Identify container by file signature, ignoring the extension."""
    if len(header) < 12:
        return None
    if header[4:8] == b"ftyp":
        return "mp4"  # mp4 / mov / m4a family
    if header[:4] == b"RIFF" and header[8:12] == b"AVI ":
        return "avi"
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "wav"
    if header[:4] == b"\x1a\x45\xdf\xa3":
        return "matroska"  # mkv / webm
    if header[:3] == b"ID3" or (header[0] == 0xFF and (header[1] & 0xE0) == 0xE0):
        return "mp3"
    return None


_EXT_KIND = {
    ".mp4": "mp4",
    ".mov": "mp4",
    ".m4a": "mp4",
    ".avi": "avi",
    ".wav": "wav",
    ".mkv": "matroska",
    ".webm": "matroska",
    ".mp3": "mp3",
}


def validate_signature(filename: str, header: bytes) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise MediaError(f"Unsupported file type '{ext or 'unknown'}'. Allowed: MP4, MOV, AVI, MKV, MP3, WAV, M4A, WebM.")
    kind = sniff_kind(header)
    if kind is None or kind != _EXT_KIND[ext]:
        raise MediaError("File contents do not match a supported audio/video format.")


def probe(path: Path) -> float:
    """Open with PyAV: returns duration in seconds; raises MediaError for corrupt/no-audio files."""
    import av

    try:
        with av.open(str(path)) as container:
            if not any(s.type == "audio" for s in container.streams):
                raise MediaError("The recording has no audio track.")
            if container.duration:
                return container.duration / 1_000_000
            for s in container.streams:
                if s.type == "audio" and s.duration and s.time_base:
                    return float(s.duration * s.time_base)
            return 0.0
    except MediaError:
        raise
    except Exception as exc:  # av raises many types for malformed input
        raise MediaError("The file could not be read; it may be corrupted.") from exc


def ffmpeg_path() -> str:
    s = get_settings()
    if s.ffmpeg_binary:
        return s.ffmpeg_binary
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def extract_audio(src: Path, dst: Path, timeout: int = 3600) -> None:
    """Extract 16 kHz mono WAV for Whisper. No shell; args passed as list."""
    cmd = [ffmpeg_path(), "-nostdin", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", str(dst)]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)  # noqa: S603
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Audio extraction timed out.") from exc
    if r.returncode != 0 or not dst.exists() or dst.stat().st_size < 100:
        raise MediaError("Audio extraction failed; the file may be corrupted.")
