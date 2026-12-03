"""Transcription worker: `python -m app.worker`. Scale horizontally; GPU hosts set WHISPER_DEVICE=cuda."""

import logging
import time

from .db import init_db, session_factory
from .services import jobs

log = logging.getLogger("meetingscribe.worker")


def run_once() -> bool:
    with session_factory()() as db:
        job = jobs.claim_next(db)
        if not job:
            return False
        jobs.run_job(db, job)
        return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    init_db()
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
