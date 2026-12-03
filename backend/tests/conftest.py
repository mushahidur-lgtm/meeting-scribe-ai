import math
import struct
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("TRANSCRIPTION_ENGINE", "fake")
    monkeypatch.setenv("SUMMARY_PROVIDER", "fake")
    monkeypatch.setenv("EMAIL_BACKEND", "console")
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "1000")
    from app import db
    from app.config import get_settings
    from app.security import limiter

    get_settings.cache_clear()
    db.reset_engine()
    limiter.hits.clear()
    yield tmp_path
    db.reset_engine()
    get_settings.cache_clear()


@pytest.fixture
def client(env):
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


def make_wav(path: Path, seconds: float = 1.0) -> Path:
    rate = 16000
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i / 20))) for i in range(int(rate * seconds))))
    return path


@pytest.fixture
def wav(tmp_path) -> Path:
    return make_wav(tmp_path / "meeting.wav")


@pytest.fixture
def uploaded(client, wav):
    r = client.post("/api/meetings/upload", data={"title": "Weekly Sync"},
                    files={"file": ("meeting.wav", wav.read_bytes(), "audio/wav")})
    assert r.status_code == 201, r.text
    return r.json()


def run_worker():
    from app import worker

    assert worker.run_once()


@pytest.fixture
def transcribed(client, uploaded):
    run_worker()
    return uploaded["id"]
