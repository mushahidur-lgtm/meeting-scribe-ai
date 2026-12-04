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

## Quick start (Windows, local-first)

Runs entirely on your PC at **http://localhost:3000**: no Docker, VPS, domain or paid hosting. Needs Python 3.12 (3.11-3.13 work) and Node.js 22+.

```powershell
git clone https://github.com/mushahidur-lgtm/meeting-scribe-ai.git
cd meeting-scribe-ai
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1     # once
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1     # opens http://localhost:3000
```

| Command | Purpose |
|---|---|
| `.\scripts\status.ps1` | component health and storage locations |
| `.\scripts\doctor.ps1` | diagnostics (no secrets printed) |
| `.\scripts\stop.ps1` | stops only this app's processes |
| `.\scripts\backup.ps1` | verified backup of database + recordings (`-Restore <zip>` to restore) |

Transcription (Faster-Whisper) runs locally; the model downloads once on first use. Notes use `SUMMARY_PROVIDER=fake` (placeholder) until you configure a provider in `backend\.env`: with Anthropic the transcript **text** is sent to Anthropic, audio never leaves your PC. Full guide: [docs/LOCAL-WINDOWS.md](docs/LOCAL-WINDOWS.md). Spec compliance and gaps: [docs/TRACEABILITY.md](docs/TRACEABILITY.md), [docs/BACKLOG.md](docs/BACKLOG.md).

<details><summary>Manual setup (what the scripts do)</summary>

```powershell
Copy-Item .env.example backend\.env     # then set CORS_ORIGINS=http://localhost:3000
cd backend; py -3.12 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000   # API
.\.venv\Scripts\python.exe -m app.worker                                           # worker (second window)
cd ..\frontend; npm ci; "NEXT_PUBLIC_API_ORIGIN=http://localhost:8000" | Set-Content .env.local
npm run build; node node_modules\next\dist\bin\next start -H 127.0.0.1 -p 3000   # web (third window)
```
Large uploads bypass the Next.js proxy and go straight to `NEXT_PUBLIC_API_ORIGIN`, so open the app at `localhost`, not `127.0.0.1`.
</details>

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
cd backend;  .\.venv\Scripts\python.exe -m pytest -q          # API, DB, security, DOCX, SMTP (mock server), backup/restore
cd frontend; npm test                                          # component tests (Vitest)
cd frontend; npx playwright install chromium; npm run e2e      # browser tests against the real stack
```

Details and the opt-in real-Whisper smoke test: [docs/TESTING.md](docs/TESTING.md).

## Deployment

The Docker/VPS deployment is kept for possible future use and is **not needed** for local use. GitHub Pages cannot host this app. Use the Docker Compose stack (Caddy, Next.js, FastAPI, worker, Postgres, shared volume) on any VM: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## License

MIT, see [LICENSE](LICENSE).
