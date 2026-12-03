from app.services import media


def test_valid_upload_queues_job(client, uploaded):
    assert uploaded["processing_status"] == "queued"
    assert uploaded["recording_duration"] > 0.5
    assert client.get("/api/meetings").json()["total"] == 1


def test_rejects_bad_extension(client):
    r = client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.exe", b"MZ" + b"0" * 100)})
    assert r.status_code == 415


def test_rejects_wrong_signature(client):
    r = client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.mp4", b"not really a video at all")})
    assert r.status_code == 415


def test_rejects_extension_signature_mismatch(client, wav):
    r = client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.mp4", wav.read_bytes())})
    assert r.status_code == 415


def test_rejects_corrupt_media(client):
    body = b"RIFF\x24\x00\x00\x00WAVE" + b"\x00" * 200
    r = client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.wav", body)})
    assert r.status_code == 422


def test_rejects_empty_and_missing_title(client, wav):
    assert client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.wav", b"")}).status_code in (400, 415)
    assert client.post("/api/meetings/upload", data={}, files={"file": ("a.wav", wav.read_bytes())}).status_code == 422


def test_size_limit_enforced_while_streaming(client, wav, monkeypatch):
    client.put("/api/settings", json={"max_upload_mb": 1})
    big = wav.read_bytes() + b"\0" * (2 * 1024 * 1024)
    r = client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.wav", big)})
    assert r.status_code == 413
    from app.config import get_settings

    assert not list(get_settings().tmp_dir.glob("up-*"))  # temp file cleaned up


def test_path_traversal_filename_is_sanitised(client, wav):
    r = client.post("/api/meetings/upload", data={"title": "x"},
                    files={"file": ("../../etc/passwd.wav", wav.read_bytes())})
    assert r.status_code == 201
    assert "/" not in r.json()["original_filename"] and ".." not in r.json()["original_filename"]
    from app.config import get_settings

    files = list(get_settings().uploads_dir.iterdir())
    assert len(files) == 1 and files[0].parent == get_settings().uploads_dir


def test_safe_filename_unit():
    assert media.safe_filename("..\\..\\a b<c>.mp4") == "a b_c_.mp4"
    assert media.safe_filename("") == "recording"
