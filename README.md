# MeetingScribe AI

Turn meeting recordings (video or audio) into transcripts, structured minutes, action items and editable Word documents, then email them. Transcription is **self-hosted** (FFmpeg + Faster-Whisper): no paid transcription API.

* **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS, Radix primitives, Lucide icons
* **Backend:** FastAPI, Pydantic, SQLAlchemy, Alembic, python-docx
* **Processing:** FFmpeg, Faster-Whisper in a separate worker process fed by a DB-backed job queue
* **Summaries:** pluggable LLM provider (Anthropic, any OpenAI-compatible endpoint such as a local Ollama, or a deterministic fake for tests)

See [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [docs/API.md](docs/API.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/TESTING.md](docs/TESTING.md).

## Features

Upload (drag and drop, progress, signature validation) · transcript with timestamps, speaker labels, search, edit, restore original · AI minutes in four formats (executive, detailed, brief, actions only) with a grounding check on names and deadlines · editable notes · DOCX export (transcript, minutes, combined) · email with confirmation, delivery log and manual-download fallback · dashboard with search and filters · settings, retention and data deletion · light and dark themes.

Honest limits: speaker **diarization is not bundled** (it needs pyannote and a Hugging Face token). Without it the transcript has no speaker labels, the UI says so, and you assign and rename speakers by hand. Notes are edited as plain text fields, not a rich-text editor.

## Local setup (Windows PowerShell)

Prerequisites: Python 3.11+ (3.12 recommended), Node 22+. FFmpeg is optional: a bundled binary (imageio-ffmpeg) is used if `ffmpeg` is not on PATH.

```powershell
git clone <your-repo-url> meeting-scribe-ai
cd meeting-scribe-ai
Copy-Item .env.example backend\.env

# Backend
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000      # terminal 1: API

# Worker (separate terminal; does the transcription)
.\.venv\Scripts\python.exe -m app.worker                             # terminal 2

# Frontend (separate terminal)
cd ..\frontend
npm install
npm run dev                                                           # http://localhost:3000
```

The dev server proxies `/api` to `http://127.0.0.1:8000`. **Large uploads bypass that proxy** (it resets long requests): create `frontend/.env.local` with

```
NEXT_PUBLIC_API_ORIGIN=http://localhost:8000
```

and set `CORS_ORIGINS=http://localhost:3000` in `backend/.env`.

For a quick demo without models or an AI key set `TRANSCRIPTION_ENGINE=fake` and `SUMMARY_PROVIDER=fake`. For real use leave the engine as `faster_whisper` (the model downloads on first use) and configure a summary provider in `backend/.env`.

## Hardware requirements (local transcription)

| Model | Approx. RAM (CPU int8) | Speed on a modern 8-core CPU | Use for |
|---|---|---|---|
| tiny | ~1 GB | several times real time | quick drafts |
| base (default) | ~1 GB | ~2-4x real time | most meetings |
| small | ~2 GB | ~1-2x real time | better accuracy |
| medium | ~5 GB | ~0.3-0.5x real time | difficult audio |
| large-v3 | ~10 GB | GPU strongly recommended | best accuracy |

These are rough planning figures, not benchmarks from this repository. Storage: roughly the size of your uploads plus 1-3 GB for downloaded models. GPU: set `WHISPER_DEVICE=cuda` and `WHISPER_COMPUTE_TYPE=float16` on an NVIDIA host. CPU is the supported baseline.

## Tests

```powershell
cd backend;  .\.venv\Scripts\python.exe -m pytest -q          # API, DB, security, DOCX, SMTP (mock server)
cd frontend; npm test                                          # component tests (Vitest)
cd frontend; npx playwright install chromium; npm run e2e      # browser tests against the real stack
```

Details and the opt-in real-Whisper smoke test: [docs/TESTING.md](docs/TESTING.md).

## Deployment

GitHub Pages cannot host this app. Use the Docker Compose stack (Caddy, Next.js, FastAPI, worker, Postgres, shared volume) on any VM: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## License

MIT, see [LICENSE](LICENSE).
