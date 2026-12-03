# Architecture

```
Browser ──HTTPS──> Caddy ──/api/*──> FastAPI (api) ──> Postgres / SQLite
                     │                    │  enqueue job
                     └──everything else─> Next.js     ▼
                                         Job table <── worker (FFmpeg + Faster-Whisper)
                                              shared recordings volume (API writes, worker reads)
```

| Concern | Where | Notes |
|---|---|---|
| Frontend hosting | Next.js container (or any Node host) | Client-rendered pages; talks only to `/api`. |
| API | `backend/app` (FastAPI) | Auth, validation, CRUD, exports, email. Never runs transcription. |
| Transcription worker | `python -m app.worker` | Polls the `jobs` table, claims atomically, heartbeats, retries stale jobs. Scale by running more workers; GPU hosts set `WHISPER_DEVICE=cuda`. |
| Database | SQLite (dev) / PostgreSQL (prod) | Alembic migrations run at startup. JSON columns hold segments and summary lists. |
| File storage | Local volume (`STORAGE_DIR`) | The API and worker must share it. For several hosts, move to object storage (see below). |

## Key decisions

* **DB-backed queue, not in-process tasks.** A long transcription must survive API restarts and run on a different machine. Jobs are claimed with a compare-and-set `UPDATE`; a live worker refreshes `heartbeat_at` every 30 s; jobs without a heartbeat for 30 min return to the queue.
* **Swappable engines selected by environment:** `TRANSCRIPTION_ENGINE` (`faster_whisper` | `fake`), `SUMMARY_PROVIDER` (`anthropic` | `openai_compatible` | `fake`), `EMAIL_BACKEND` (`smtp` | `console`). Tests and CI use the fakes; production refuses to start with them.
* **Original transcript is immutable.** `transcripts.original_segments` is written once; edits go to `segments`; `POST .../transcript/restore` copies the original back.
* **Transcription confidence is not speaker confidence.** Segments carry a Whisper-derived wording confidence and an "uncertain" flag. Speaker labels exist only when a diarizer produced them (`diarization: applied`).
* **Summary fidelity.** The model must return JSON that validates against a Pydantic schema; afterwards every action-item assignee/deadline must literally appear in the transcript (or known attendee names) as a whole word, otherwise it is reset to "Not specified".
* **Uploads:** `Content-Length` is required and capped before the body is read; the first bytes are checked against file signatures; PyAV must open the file and find an audio stream; names are sanitised and files stored under random ids.
* **Single-origin deployment.** Caddy serves the UI and `/api` from one origin so the httpOnly session cookie needs no CORS. The Next.js `/api` rewrite exists for local development only; it resets large uploads, so the browser uploads straight to the API when `NEXT_PUBLIC_API_ORIGIN` is set.

## Moving to object storage / other mail providers

Recording access is concentrated in `services/jobs.py` (`storage_dir / recording_path`) and `routers/meetings.py` (upload). Replace those two points with a storage interface (S3 `get_object` to a temp file for the worker). Email goes through `services/emailer.py`'s `EmailBackend` protocol; a Gmail OAuth backend only needs to implement `send(Outgoing)`.
