"""Opt-in smoke test of the real FFmpeg + Faster-Whisper path (downloads the `tiny` model once).
Run with: RUN_WHISPER_SMOKE=1 pytest tests/test_real_engine.py"""

import os
import subprocess

import pytest

from app.services import media
from tests.conftest import make_wav

pytestmark = pytest.mark.skipif(not os.environ.get("RUN_WHISPER_SMOKE"), reason="set RUN_WHISPER_SMOKE=1 to run")


def test_mp4_upload_to_real_transcription(client, tmp_path, monkeypatch):
    wav = make_wav(tmp_path / "t.wav", 3)
    mp4 = tmp_path / "t.mp4"
    subprocess.run(  # noqa: S603
        [
            media.ffmpeg_path(),
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=160x120:d=3",
            "-i",
            str(wav),
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(mp4),
        ],
        check=True,
        capture_output=True,
    )
    monkeypatch.setenv("TRANSCRIPTION_ENGINE", "faster_whisper")
    monkeypatch.setenv("WHISPER_MODEL", "tiny")
    from app.config import get_settings

    get_settings.cache_clear()
    r = client.post("/api/meetings/upload", data={"title": "Real"}, files={"file": ("t.mp4", mp4.read_bytes())})
    assert r.status_code == 201, r.text
    assert r.json()["recording_duration"] == pytest.approx(3, abs=0.5)
    from app import worker

    assert worker.run_once()
    st = client.get(f"/api/meetings/{r.json()['id']}/status").json()
    assert st["status"] == "transcribed", st  # a tone has no speech: zero segments is a valid result
    t = client.get(f"/api/meetings/{r.json()['id']}/transcript").json()
    assert t["model_name"] == "tiny" and t["diarization"] == "unavailable"
