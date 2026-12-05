"""Transcription worker: `python -m app.worker`. Scale horizontally; GPU hosts set WHISPER_DEVICE=cuda."""

import logging
import threading
import time

from sqlalchemy import update

from .config import get_settings
from .db import init_db, session_factory
from .models import Job
from .services import jobs

log = logging.getLogger("meetingscribe.worker")


def run_once() -> bool:
    with session_factory()() as db:
        job = jobs.claim_next(db)
        if not job:
            return False
        jobs.run_job(db, job)
        return True


def _touch_heartbeat_forever(interval: float = 5.0) -> None:
    """Touch the heartbeat file from a side thread so start/doctor/status can tell the worker is alive
    even while a long transcription blocks the main loop."""
    path = get_settings().heartbeat_path
    while True:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(str(time.time()), encoding="ascii")
        except OSError:
            log.warning("could not write worker heartbeat file")
        time.sleep(interval)


def requeue_orphans() -> int:
    """Single-worker mode: jobs left 'running' by a previous worker process go back to the queue."""
    with session_factory()() as db:
        res = db.execute(update(Job).where(Job.status == "running").values(status="queued"))
        db.commit()
        return getattr(res, "rowcount", 0) or 0


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    init_db()
    if get_settings().worker_requeue_on_start:
        n = requeue_orphans()
        if n:
            log.info("requeued %d interrupted job(s)", n)
    threading.Thread(target=_touch_heartbeat_forever, daemon=True).start()
    log.info("worker started")
    print("worker started", flush=True)
    last_purge = 0.0
    while True:
        if not run_once():
            if time.time() - last_purge > 3600:
                with session_factory()() as db:
                    jobs.purge_expired(db)
                last_purge = time.time()
            time.sleep(2)


if __name__ == "__main__":
    main()
