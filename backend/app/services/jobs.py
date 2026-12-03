"""DB-backed job queue. The API enqueues; app.worker (separate process) executes."""

import logging
import shutil
import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Job, Meeting, Transcript
from . import media
from . import prefs as prefs_svc
from .transcription import get_engine

log = logging.getLogger("meetingscribe.jobs")
STALE_AFTER = timedelta(minutes=30)  # a live worker heartbeats every HEARTBEAT_EVERY seconds
HEARTBEAT_EVERY = 30
ACTIVE = ("queued", "extracting", "transcribing")


def _now() -> datetime:
    return datetime.now(UTC)


def enqueue(db: Session, meeting: Meeting) -> Job:
    job = Job(meeting_id=meeting.id, kind="transcribe")
    meeting.processing_status, meeting.progress, meeting.status_detail = "queued", 0.0, "Waiting for a worker"
    db.add(job)
    db.commit()
    return job


def claim_next(db: Session) -> Job | None:
    """Atomically claim a queued job (and requeue jobs whose worker died)."""
    cutoff = _now() - STALE_AFTER
    db.execute(update(Job).where(Job.status == "running", Job.heartbeat_at < cutoff).values(status="queued"))
    db.commit()
    for job in db.scalars(select(Job).where(Job.status == "queued").order_by(Job.created_at).limit(5)):
        res = db.execute(
            update(Job)
            .where(Job.id == job.id, Job.status == "queued")
            .values(status="running", started_at=_now(), heartbeat_at=_now(), attempts=Job.attempts + 1)
        )
        db.commit()
        if getattr(res, "rowcount", 0) == 1:
            db.refresh(job)
            return job
    return None


def _heartbeat(job_id: str, stop: threading.Event) -> None:
    """Keep the job alive during phases with no progress callbacks (extraction, model load)."""
    from ..db import session_factory

    while not stop.wait(HEARTBEAT_EVERY):
        try:
            with session_factory()() as db:
                db.execute(update(Job).where(Job.id == job_id, Job.status == "running").values(heartbeat_at=_now()))
                db.commit()
        except Exception:  # noqa: BLE001 - heartbeat is best effort
            log.warning("heartbeat failed for job %s", job_id)


def _speaker_label(raw: str, index: int) -> str:
    tail = raw.rsplit("_", 1)[-1]
    return f"Speaker {int(tail) + 1}" if tail.isdigit() else f"Speaker {index + 1}"


def _set(db: Session, meeting: Meeting, status: str, progress: float, detail: str | None) -> None:
    meeting.processing_status, meeting.progress, meeting.status_detail = status, progress, detail
    db.commit()


def run_job(db: Session, job: Job) -> None:
    s = get_settings()
    meeting = db.get(Meeting, job.meeting_id)
    if meeting is None or not meeting.recording_path:
        job.status, job.error = "failed", "Recording missing"
        db.commit()
        return
    job_id, meeting_id = job.id, job.meeting_id
    tmp = s.tmp_dir / job.id
    stop_hb = threading.Event()
    threading.Thread(target=_heartbeat, args=(job.id, stop_hb), daemon=True).start()
    try:
        tmp.mkdir(parents=True, exist_ok=True)
        src = s.storage_dir / meeting.recording_path
        _set(db, meeting, "extracting", 0.05, "Extracting audio")
        wav = tmp / "audio.wav"
        media.extract_audio(src, wav)
        _set(db, meeting, "transcribing", 0.1, "Transcribing")

        last = [0.0]

        def progress(frac: float) -> None:
            if frac - last[0] >= 0.02 or frac >= 1:
                last[0] = frac
                meeting.progress = 0.1 + 0.85 * frac
                job.heartbeat_at = _now()
                db.commit()

        result = get_engine(prefs_svc.load(db).whisper_model).transcribe(wav, meeting.language, progress)
        segs = [
            {
                "id": i,
                "start": round(x.start, 2),
                "end": round(x.end, 2),
                "text": x.text,
                "speaker": x.speaker,
                "uncertain": x.uncertain,
                "confidence": None if x.confidence is None else round(x.confidence, 3),
            }
            for i, x in enumerate(result.segments)
        ]
        speakers = {sp: _speaker_label(sp, i) for i, sp in enumerate(sorted({x["speaker"] for x in segs if x["speaker"]}))}
        if meeting.transcript:
            db.delete(meeting.transcript)
            db.flush()
        db.add(
            Transcript(
                meeting_id=meeting.id,
                full_text="\n".join(x["text"] for x in segs),
                segments=segs,
                original_segments=[dict(x) for x in segs],
                speakers=speakers,
                language=result.language,
                diarization=result.diarization,
                model_name=result.model,
            )
        )
        meeting.language = result.language
        meeting.recording_duration = meeting.recording_duration or result.duration
        job.status = "done"
        _set(db, meeting, "transcribed", 1.0, None)
    except Exception as exc:  # noqa: BLE001 - job boundary: record safe message, log type only
        log.error("job %s failed: %s", job.id, type(exc).__name__, exc_info=True)  # traceback only; never transcript text
        msg = str(exc) if isinstance(exc, media.MediaError) else f"Transcription failed ({type(exc).__name__})."
        db.rollback()
        # Core UPDATEs: if the meeting/job were deleted meanwhile these simply match zero rows.
        db.execute(update(Job).where(Job.id == job_id).values(status="failed", error=msg[:500]))
        db.execute(update(Meeting).where(Meeting.id == meeting_id).values(processing_status="failed", status_detail=msg[:500]))
        db.commit()
    finally:
        stop_hb.set()
        shutil.rmtree(tmp, ignore_errors=True)


def purge_expired(db: Session) -> int:
    """Retention: delete recordings (and meetings) older than RETENTION_DAYS."""
    days = prefs_svc.load(db).retention_days
    if days <= 0:
        return 0
    cutoff = _now() - timedelta(days=days)
    old = list(db.scalars(select(Meeting).where(Meeting.created_at < cutoff, Meeting.processing_status.notin_(ACTIVE))))
    for m in old:
        delete_meeting(db, m)
    return len(old)


def delete_meeting(db: Session, meeting: Meeting) -> None:
    s = get_settings()
    if meeting.recording_path:
        p = (s.storage_dir / meeting.recording_path).resolve()
        if s.storage_dir.resolve() in p.parents:
            p.unlink(missing_ok=True)
    db.delete(meeting)
    db.commit()
