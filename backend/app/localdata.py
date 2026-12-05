"""Local-data tooling used by the Windows scripts: backup, verify, restore and a secret-free config report.

    python -m app.localdata info                         # JSON of resolved, non-secret settings
    python -m app.localdata backup [--dest DIR]          # timestamped, verified zip; never overwrites
    python -m app.localdata verify FILE.zip
    python -m app.localdata restore FILE.zip [--yes]     # refuses while the worker heartbeat is fresh; moves old data aside

What a backup holds: a consistent SQLite snapshot (sqlite3 online-backup API, safe in WAL mode and while the
app is running), every file under <storage>/recordings, and a manifest with SHA-256 hashes.
What it never holds: environment files, API keys, SMTP passwords, session secrets, <storage>/tmp, the worker
heartbeat file, test fixtures. Source data is never deleted by backup or restore.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from .config import Settings, get_settings

FORMAT = 1
DB_ENTRY = "database/meetingscribe.db"
REC_PREFIX = "recordings/"
MANIFEST = "manifest.json"
HEARTBEAT_FRESH_SECONDS = 20


class DataError(Exception):
    """A user-facing problem (printed without a traceback)."""


# ---------------------------------------------------------------- settings helpers
def sqlite_path(s: Settings) -> Path:
    url = make_url(s.database_url)
    if not url.drivername.startswith("sqlite"):
        raise DataError("Backups support the local SQLite database only. For PostgreSQL use pg_dump plus a copy of the recordings.")
    if not url.database or url.database == ":memory:":
        raise DataError("DATABASE_URL does not point at a database file.")
    return Path(url.database).resolve()


def storage_root(s: Settings) -> Path:
    return s.storage_dir.resolve()


def worker_alive(s: Settings) -> bool:
    try:
        return time.time() - s.heartbeat_path.stat().st_mtime < HEARTBEAT_FRESH_SECONDS
    except OSError:
        return False


def _ffmpeg(s: Settings) -> str | None:
    if s.ffmpeg_binary and Path(s.ffmpeg_binary).exists():
        return str(Path(s.ffmpeg_binary))
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


def _can_import(name: str) -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def info() -> dict:
    """Resolved configuration with no secrets: booleans and paths only."""
    s = get_settings()
    url = make_url(s.database_url)
    is_sqlite = url.drivername.startswith("sqlite")
    return {
        "app_env": s.app_env,
        "python": sys.version.split()[0],
        "database": {
            "kind": url.drivername,
            "path": str(sqlite_path(s)) if is_sqlite and url.database and url.database != ":memory:" else None,
        },
        "storage_dir": str(storage_root(s)),
        "recordings_dir": str(s.uploads_dir.resolve()),
        "tmp_dir": str(s.tmp_dir.resolve()),
        "heartbeat_file": str(s.heartbeat_path.resolve()),
        "transcription_engine": s.transcription_engine,
        "whisper_model": s.whisper_model,
        "whisper_device": s.whisper_device,
        "whisper_model_dir": str(s.whisper_model_dir) if s.whisper_model_dir else None,
        "summary_provider": s.summary_provider,
        "ai_model": s.ai_model,
        "ai_configured": s.ai_configured,
        "external_ai": s.external_ai,
        "email_backend": s.email_backend,
        "smtp_configured": s.smtp_configured,
        "admin_password_set": bool(s.admin_password),
        "session_secret_is_default": s.session_secret.startswith(("dev-", "change-me")) or len(s.session_secret) < 32,
        "cors_origins": s.cors_origins,
        "max_upload_mb": s.max_upload_mb,
        "retention_days": s.retention_days,
        "worker_requeue_on_start": s.worker_requeue_on_start,
        "ffmpeg": _ffmpeg(s),
        "faster_whisper_installed": _can_import("faster_whisper"),
        "worker_alive": worker_alive(s),
    }


# ---------------------------------------------------------------- backup
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_db(src: Path, dest: Path) -> None:
    """Consistent copy using SQLite's online-backup API (handles WAL and concurrent writers)."""
    if not src.exists():
        raise DataError(f"Database file not found: {src}")
    source = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        target = sqlite3.connect(dest)
        try:
            source.backup(target)
            target.execute("PRAGMA journal_mode=DELETE")  # single self-contained file
        finally:
            target.close()
    finally:
        source.close()


def _free_name(dest_dir: Path, stamp: str) -> Path:
    for n in range(100):
        name = f"meetingscribe-backup-{stamp}" + (f"-{n}" if n else "") + ".zip"
        p = dest_dir / name
        if not p.exists():
            return p
    raise DataError("Could not find an unused backup file name.")


def create_backup(dest_dir: Path | None = None) -> Path:
    s = get_settings()
    db = sqlite_path(s)
    dest_dir = (dest_dir or (Path.cwd().parent / "backups")).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    final = _free_name(dest_dir, stamp)
    partial = final.with_name(final.name + ".partial")
    rec_root = s.uploads_dir.resolve()
    work = Path(tempfile.mkdtemp(prefix="ms-backup-"))
    try:
        snap = work / "snapshot.db"
        snapshot_db(db, snap)
        entries: list[dict] = [{"path": DB_ENTRY, "size": snap.stat().st_size, "sha256": _sha256(snap)}]
        with zipfile.ZipFile(partial, "x", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
            zf.write(snap, DB_ENTRY)
            if rec_root.is_dir():
                for f in sorted(rec_root.rglob("*")):
                    if f.is_symlink() or not f.is_file():
                        continue
                    rel = REC_PREFIX + f.relative_to(rec_root).as_posix()
                    entries.append({"path": rel, "size": f.stat().st_size, "sha256": _sha256(f)})
                    zf.write(f, rel)
            manifest = {
                "format": FORMAT,
                "created_at": datetime.now(UTC).isoformat(),
                "note": "No environment files, API keys, SMTP passwords or session secrets are included.",
                "files": entries,
            }
            zf.writestr(MANIFEST, json.dumps(manifest, indent=2))
        problems = verify_backup(partial)
        if problems:
            raise DataError("Backup verification failed: " + "; ".join(problems[:5]))
        if final.exists():
            raise DataError(f"Refusing to overwrite existing backup {final}")
        os.replace(partial, final)
        return final
    finally:
        shutil.rmtree(work, ignore_errors=True)
        partial.unlink(missing_ok=True)


def verify_backup(archive: Path) -> list[str]:
    """Return a list of problems (empty = intact): zip CRCs, manifest hashes, SQLite integrity_check."""
    problems: list[str] = []
    try:
        zf = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, OSError) as exc:
        return [f"not a readable zip archive ({type(exc).__name__})"]
    with zf:
        bad = zf.testzip()
        if bad:
            problems.append(f"corrupt entry: {bad}")
        try:
            manifest = json.loads(zf.read(MANIFEST))
        except (KeyError, ValueError):
            return [*problems, "manifest.json missing or unreadable"]
        names = set(zf.namelist())
        for e in manifest.get("files", []):
            if e["path"] not in names:
                problems.append(f"missing entry: {e['path']}")
                continue
            h = hashlib.sha256()
            with zf.open(e["path"]) as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(chunk)
            if h.hexdigest() != e["sha256"]:
                problems.append(f"checksum mismatch: {e['path']}")
        if DB_ENTRY not in names:
            problems.append("database snapshot missing")
        elif not problems:
            with tempfile.TemporaryDirectory(prefix="ms-verify-") as d:
                dbf = Path(d) / "v.db"
                dbf.write_bytes(zf.read(DB_ENTRY))
                con = sqlite3.connect(dbf)
                try:
                    res = con.execute("PRAGMA integrity_check").fetchone()
                    if not res or res[0] != "ok":
                        problems.append(f"SQLite integrity_check: {res[0] if res else 'no result'}")
                finally:
                    con.close()
    return problems


# ---------------------------------------------------------------- restore
def restore_backup(archive: Path) -> dict:
    s = get_settings()
    if worker_alive(s):
        raise DataError("The application appears to be running (worker heartbeat is fresh). Run .\\scripts\\stop.ps1 first.")
    problems = verify_backup(archive)
    if problems:
        raise DataError("Backup failed verification, nothing was changed: " + "; ".join(problems[:5]))
    db = sqlite_path(s)
    root = storage_root(s)
    rec_root = s.uploads_dir.resolve()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    aside = root / f"pre-restore-{stamp}"
    aside.mkdir(parents=True, exist_ok=False)
    moved: list[tuple[Path, Path]] = []  # (original, new location)
    try:
        for p in (db, db.with_name(db.name + "-wal"), db.with_name(db.name + "-shm")):
            if p.exists():
                shutil.move(str(p), str(aside / p.name))
                moved.append((p, aside / p.name))
        if rec_root.exists():
            shutil.move(str(rec_root), str(aside / "recordings"))
            moved.append((rec_root, aside / "recordings"))
        db.parent.mkdir(parents=True, exist_ok=True)
        rec_root.mkdir(parents=True, exist_ok=True)
        restored = _extract(archive, db, rec_root)
    except Exception as exc:
        # Put the previous data back so a failed restore leaves the app as it was.
        try:
            db.unlink(missing_ok=True)
            shutil.rmtree(rec_root, ignore_errors=True)
            for orig, new in reversed(moved):
                if new.exists():
                    shutil.move(str(new), str(orig))
        except OSError as rollback_exc:
            raise DataError(
                f"Restore failed ({exc}) and the automatic rollback failed ({rollback_exc}). Your previous data is intact in: {aside}"
            ) from exc
        msg = f"Restore failed ({exc}); your previous data was put back unchanged."
        raise DataError(msg) from exc
    con = sqlite3.connect(db)
    try:
        meetings = con.execute("SELECT count(*) FROM meetings").fetchone()[0]
        transcripts = con.execute("SELECT count(*) FROM transcripts").fetchone()[0]
    finally:
        con.close()
    return {
        "restored_recordings": restored,
        "meetings": meetings,
        "transcripts": transcripts,
        "previous_data_moved_to": str(aside),
        "moved": [o.name + ("/" if n.is_dir() else "") for o, n in moved],
    }


def _extract(archive: Path, db: Path, rec_root: Path) -> int:
    restored = 0
    with zipfile.ZipFile(archive) as zf:
        db.write_bytes(zf.read(DB_ENTRY))
        for name in zf.namelist():
            if not name.startswith(REC_PREFIX) or name.endswith("/"):
                continue
            target = (rec_root / name[len(REC_PREFIX) :]).resolve()
            if rec_root not in target.parents:  # zip-slip guard
                raise DataError(f"Unsafe path in archive: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(name) as src, target.open("wb") as out:
                shutil.copyfileobj(src, out)
            restored += 1
    return restored


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.localdata")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    b = sub.add_parser("backup")
    b.add_argument("--dest", type=Path)
    v = sub.add_parser("verify")
    v.add_argument("archive", type=Path)
    r = sub.add_parser("restore")
    r.add_argument("archive", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "info":
            print(json.dumps(info(), indent=2))
        elif a.cmd == "backup":
            out = create_backup(a.dest)
            print(json.dumps({"backup": str(out), "size": out.stat().st_size}))
        elif a.cmd == "verify":
            problems = verify_backup(a.archive)
            print(json.dumps({"ok": not problems, "problems": problems}))
            return 0 if not problems else 1
        elif a.cmd == "restore":
            print(json.dumps(restore_backup(a.archive), indent=2))
    except DataError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
