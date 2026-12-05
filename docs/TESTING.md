# Testing

| Suite | Command (from repo root) | Covers |
|---|---|---|
| Backend (pytest) | `cd backend; .\.venv\Scripts\python.exe -m pytest -q` | API, DB cascade deletion, upload validation (signatures, size, traversal), job queue, transcription workflow with the fake engine, summary grounding, DOCX content, SMTP delivery against an in-process mock server, auth, rate limits, migrations |
| Real engine smoke | `$env:RUN_WHISPER_SMOKE=1; cd backend; .\.venv\Scripts\python.exe -m pytest tests\test_real_engine.py` | Real MP4 -> FFmpeg -> Faster-Whisper `tiny` (downloads the model once). Uses a tone, so it checks the pipeline, not word accuracy |
| Frontend unit (Vitest) | `cd frontend; npm test` | Components, validation, formatting |
| Browser e2e (Playwright) | `cd frontend; npx playwright install chromium; npm run e2e` | The real built app + API + worker + mock SMTP: upload, invalid files, processing, transcript edit/restore, summaries, notes, three DOCX downloads, email validation and confirmation, history, deletion, responsive widths, dark mode, 80 MB upload |
| Lint / types | `ruff check .`, `npx pyright --pythonpath .venvScriptspython.exe` (backend); `npm run lint`, `npm run typecheck` (frontend) | |
| Dependency audit | `pip-audit -r requirements.txt`, `npm audit` | |

`npm run e2e` resets `backend/storage-e2e`, starts a mock SMTP server (ports 8125/8126), API (8100), worker and Next.js (3100), and never contacts a real AI or mail service. Reports go to `frontend/playwright-report`; screenshots to `frontend/test-results/shots`; traces are kept for failures.

## Windows (local-first) checks

| What | Command |
|---|---|
| Script syntax (5.1 and 7, ASCII only) | `powershell -File .\scripts\check-syntax.ps1` and `pwsh -File .\scripts\check-syntax.ps1` |
| Script helpers (admin-password dotenv quoting round-trip, tolerant JSON parsing); also run in the Windows CI job | `powershell -ExecutionPolicy Bypass -File .\scripts\test-lib.ps1` |
| Dependency conflicts (setup warns; Windows CI fails) | `backend\.venv\Scripts\python.exe -m pip check` |
| Backup / restore / worker recovery | `cd backend; .\.venv\Scripts\python.exe -m pytest tests\test_localdata.py -q` (includes a live WAL writer during backup) |
| Real stack on localhost with a password (login, direct cross-origin upload with cookie, CORS, loopback-only binding) | start the app with `ADMIN_PASSWORD` set (and fake engines), then `$env:LOCAL_ADMIN_PASSWORD='...'; cd frontend; npm run e2e:local` |
| Diagnostics of a running stack | `.\scripts\doctor.ps1 -RequireRunning` |

The CI job `windows` (windows-latest) runs: syntax under 5.1 and 7, `setup.ps1` in an isolated copy (including config preservation and encoding checks), backend ruff/pytest, frontend lint/typecheck/Vitest, the Playwright suite, a real `start.ps1` stack with `e2e:local`, backup, `stop.ps1` with an orphan-process check, and the real Faster-Whisper smoke test (pipeline validation with a tone, not transcription accuracy). No real recordings, AI keys or SMTP are used.

See the Stage 3 pull request for the results of the runs performed on the development PC.
