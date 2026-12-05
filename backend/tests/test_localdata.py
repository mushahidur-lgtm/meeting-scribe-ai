import json
import sqlite3
import threading
import zipfile

import pytest

from app import localdata
from tests.conftest import run_worker


def _backup(env, client):
    return localdata.create_backup(env / "backups")


def test_info_has_no_secrets(client, monkeypatch):
    monkeypatch.setenv("AI_API_KEY", "sk-super-secret-value")
    monkeypatch.setenv("SMTP_PASSWORD", "hunter2hunter2")
    monkeypatch.setenv("ADMIN_PASSWORD", "my-admin-pass")
    from app.config import get_settings

    get_settings.cache_clear()
    out = json.dumps(localdata.info())
    for secret in ("sk-super-secret-value", "hunter2hunter2", "my-admin-pass"):
        assert secret not in out
    assert json.loads(out)["admin_password_set"] is True


def test_backup_contents_and_exclusions(env, client, transcribed):
    (env / "storage" / "tmp").mkdir(parents=True, exist_ok=True)
    (env / "storage" / "tmp" / "scratch.wav").write_bytes(b"x")
    (env / "storage" / ".env").write_text("AI_API_KEY=leak")
    archive = _backup(env, client)
    assert archive.name.startswith("meetingscribe-backup-") and archive.suffix == ".zip"
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        assert all(i.compress_type == zipfile.ZIP_STORED for i in zf.infolist())
    assert localdata.DB_ENTRY in names and localdata.MANIFEST in names
    assert any(n.startswith("recordings/") for n in names)
    assert not any("tmp" in n or ".env" in n or "heartbeat" in n for n in names)
    assert localdata.verify_backup(archive) == []


def test_backups_never_overwrite(env, client, monkeypatch):
    class Frozen:
        @staticmethod
        def now(tz=None):
            from datetime import datetime

            return datetime(2030, 1, 2, 3, 4, 5, tzinfo=tz)

    monkeypatch.setattr(localdata, "datetime", Frozen)
    a = localdata.create_backup(env / "backups")
    b = localdata.create_backup(env / "backups")
    assert a != b and a.exists() and b.exists()


def test_verify_detects_tampering(env, client, transcribed):
    archive = _backup(env, client)
    bad = env / "bad.zip"
    with zipfile.ZipFile(archive) as src, zipfile.ZipFile(bad, "w") as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename.startswith("recordings/"):
                data = data[:-1] + b"\x00"
            dst.writestr(info.filename, data)
    assert any("checksum mismatch" in p for p in localdata.verify_backup(bad))
    (env / "junk.zip").write_bytes(b"not a zip")
    assert localdata.verify_backup(env / "junk.zip")


def test_snapshot_is_consistent_with_live_wal_writer(env, client, transcribed):
    """A writer keeps committing in WAL mode while the backup runs; the snapshot must pass integrity_check."""
    db_path = localdata.sqlite_path(localdata.get_settings())
    stop = threading.Event()
    errors: list[Exception] = []

    def writer():
        con = sqlite3.connect(db_path, timeout=30)
        con.execute("CREATE TABLE IF NOT EXISTS churn (n INTEGER)")
        i = 0
        while not stop.is_set():
            try:
                con.execute("INSERT INTO churn VALUES (?)", (i,))
                con.commit()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
                return
            i += 1
        con.close()

    t = threading.Thread(target=writer)
    t.start()
    try:
        archives = [localdata.create_backup(env / "backups") for _ in range(3)]
    finally:
        stop.set()
        t.join()
    assert not errors
    for a in archives:
        assert localdata.verify_backup(a) == []


def test_restore_round_trip_moves_old_data_aside(env, client, transcribed, monkeypatch):
    s = localdata.get_settings()
    db_path = localdata.sqlite_path(s)
    archive = _backup(env, client)
    rec_files = sorted(p for p in s.uploads_dir.rglob("*") if p.is_file())
    assert rec_files
    original_bytes = {p.name: p.read_bytes() for p in rec_files}

    # simulate data loss, then stop the "app" (no fresh heartbeat) and restore
    client.delete(f"/api/meetings/{transcribed}")
    from app import db

    db.reset_engine()
    s.heartbeat_path.unlink(missing_ok=True)
    result = localdata.restore_backup(archive)

    assert result["meetings"] == 1 and result["transcripts"] == 1
    assert (env / "storage" / result["previous_data_moved_to"].split("\\")[-1].split("/")[-1]).exists()
    restored = {p.name: p.read_bytes() for p in s.uploads_dir.rglob("*") if p.is_file()}
    assert restored == original_bytes
    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT count(*) FROM meetings").fetchone()[0] == 1
    finally:
        con.close()
    # and the API serves it again
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as c:
        assert c.get(f"/api/meetings/{transcribed}/transcript").status_code == 200


def test_restore_refuses_while_app_running(env, client, transcribed):
    archive = _backup(env, client)
    s = localdata.get_settings()
    s.heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
    s.heartbeat_path.write_text("now")
    with pytest.raises(localdata.DataError, match="running"):
        localdata.restore_backup(archive)


def test_restore_rejects_corrupt_archive_and_changes_nothing(env, client, transcribed):
    s = localdata.get_settings()
    (env / "junk.zip").write_bytes(b"not a zip")
    s.heartbeat_path.unlink(missing_ok=True)
    with pytest.raises(localdata.DataError):
        localdata.restore_backup(env / "junk.zip")
    assert localdata.sqlite_path(s).exists() and any(s.uploads_dir.rglob("*"))


def test_non_sqlite_is_refused(env, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost/db")
    from app.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(localdata.DataError, match="SQLite"):
        localdata.create_backup(env / "backups")


def test_worker_requeues_interrupted_jobs(env, client, uploaded, monkeypatch):
    from sqlalchemy import select

    from app import worker
    from app.db import session_factory
    from app.models import Job

    with session_factory()() as db:
        job = db.scalars(select(Job)).first()
        job.status = "running"
        db.commit()
    assert worker.requeue_orphans() == 1
    with session_factory()() as db:
        assert db.scalars(select(Job)).first().status == "queued"
    run_worker()


def test_restore_failure_rolls_back_previous_data(env, client, transcribed, monkeypatch):
    s = localdata.get_settings()
    db_path = localdata.sqlite_path(s)
    archive = _backup(env, client)
    from app import db

    db.reset_engine()  # closes connections (checkpoints the WAL) before we snapshot bytes
    s.heartbeat_path.unlink(missing_ok=True)
    before = {p.name: p.read_bytes() for p in s.uploads_dir.rglob("*") if p.is_file()}
    db_before = db_path.read_bytes()

    def boom(archive, db_file, rec_root):
        db_file.write_bytes(b"partial")
        (rec_root / "half.bin").write_bytes(b"x")
        raise OSError("disk full")

    monkeypatch.setattr(localdata, "_extract", boom)
    with pytest.raises(localdata.DataError, match="put back unchanged"):
        localdata.restore_backup(archive)
    assert db_path.read_bytes() == db_before
    assert {p.name: p.read_bytes() for p in s.uploads_dir.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("pw", ["p#ss $w\"ord\\x'y {braces}", "plain-pass-123", "with space & # $HOME"])
def test_admin_password_dotenv_quoting_round_trips(env, monkeypatch, pw):
    """Mirrors the quoting setup.ps1 -SetAdminPassword writes (single quotes; backslash and quote escaped)."""
    quoted = "'" + pw.replace("\\", "\\\\").replace("'", "\\'") + "'"
    envfile = env / "pw.env"
    envfile.write_text("ADMIN_PASSWORD=" + quoted + "\n", encoding="utf-8")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    from app.config import Settings

    assert Settings(_env_file=str(envfile)).admin_password == pw
