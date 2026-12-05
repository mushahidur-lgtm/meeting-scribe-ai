# Requirement traceability (original specification vs. code)

Baseline: `prompts/01-project-spec.md`, code at commit `f402482` (Stage 3 branch `feature/windows-local-first` adds the Windows tooling).
Status values: **complete** (implemented and covered by a test), **partial**, **missing**, **unverifiable** (cannot be proven by automated tests).
"Evidence" lists the source files that implement the item; tests are named where they exist. This table was written by reading the code, not the README.

| # | Spec requirement | Implementation | Status | Action / regression risk |
|---|---|---|---|---|
| 5A | Dashboard: totals, recent meetings, status, search, date/status filters | `frontend/src/app/page.tsx`, `meetings/page.tsx`, `routers/meetings.py` (`/stats`, list filters); e2e 1, 18 | complete | none |
| 5B | Upload: drag-drop, formats MP4/MOV/AVI/MKV/MP3/WAV/M4A/WebM, size + signature validation, progress, title/date/description, corrupt-file handling | `components/meeting/dropzone.tsx`, `lib/api.ts` (XHR progress), `routers/meetings.py::upload`, `services/media.py`, `main.py` guard; pytest `test_upload.py`; e2e 3-5 | complete | none |
| 5C | FFmpeg extraction + Faster-Whisper, timestamps, languages / auto-detect, configurable models, retry on failure, progress | `services/media.py`, `services/transcription/whisper.py`, `services/jobs.py`, `worker.py`; retry = `POST /transcribe` (`force`) | complete (pipeline). Accuracy unverifiable without real recordings; smoke test checks the pipeline only | none |
| 5C | Uncertain segments marked | `uncertain`/`confidence` in segments (`jobs.py`), shown in DOCX (`docx_export.py`) and UI | complete | none |
| 5C | Speaker diarization when available | not bundled; fake engine emits labels for tests only | **missing (documented limitation)** | backlog A |
| 5C | Rename speakers | transcript page, `PUT /transcript`; e2e 8 | complete | none |
| 5D | Summary: overview, executive, discussion, decisions, actions, questions, risks, next steps; 4 formats; regenerate; provider separate from transcription | `services/summarize/*`, `schemas.py` (`risks` present), `routers/meetings.py::make_summary` | complete | none |
| 5D | Never invent names/deadlines; "Not specified" | `summarize/fidelity.py` (assignee/deadline checked against transcript); pytest `test_workflow.py` | **partial**: assignees and deadlines are checked, decisions/risks/next steps are not | backlog C |
| 5D | Background processing for long jobs | transcription is queued; **summarization is a synchronous request** | partial | backlog B |
| 5E | Transcript editor: edit, search, copy, download, regenerate, save, restore original | `meetings/[id]/transcript/page.tsx`, `routers/meetings.py` (`/transcript`, `/restore`); e2e 6-8 | complete | none |
| 5F | Notes editor (title, date, attendees, summary, discussion, decisions, actions, next steps) | `meetings/[id]/notes/page.tsx`; e2e 10, 10b | complete as **plain-text fields**; "rich text where practical" not done | backlog D |
| 5G | DOCX: transcript, minutes, combined; title page, headings, tables, numbered actions, page numbers, footer; valid editable files | `services/docx_export.py`; pytest `test_export_email.py`; e2e 11-13 now parse `word/document.xml` | complete | none |
| 5G | "Optional PDF export" | not implemented | **missing (optional)** | backlog |
| 5H | Email: To/CC/subject/body/attachments, confirmation, validation, failure handling, delivery log, manual download | `services/emailer.py`, `routers/meetings.py::send_email`, `email/page.tsx`; mock SMTP e2e 14-17 | complete (SMTP). Gmail OAuth is a **future** provider behind the `EmailBackend` protocol | backlog E |
| 5I | Settings: provider, model, language, format, email, max upload, retention, deletion | `routers/system.py`, `services/prefs.py`, `settings/page.tsx`; secrets never returned (tested) | partial: provider/model/SMTP are **env-only** by design (secrets stay out of the UI/DB) | by design |
| 6 | Responsive SaaS UI, dark mode, skeletons, empty/error states, dialogs, toasts, keyboard navigation | `components/ui/*`, `app-shell.tsx`; e2e 20 + dark mode test | complete. Built on Radix + Tailwind + cva, **not the shadcn/ui CLI** as literally named | none |
| 7 | Data model Meeting/Transcript/MeetingSummary/EmailLog + migrations | `models.py`, `migrations/versions/0001_baseline.py` | complete (plus Job, AppSetting) | none |
| 8 | API endpoints | `routers/meetings.py`, `routers/system.py`; `docs/API.md` | complete | none |
| 9 | Security: signatures, size limits, path traversal, no secrets in frontend/logs, retention, rate limits, dep checks | `main.py`, `security.py`, `jobs.py::purge_expired`; CI `security` job; `SECURITY.md` | complete; see SECURITY.md limitations | none |
| 10 | Test strategy: pytest, Vitest, Playwright (20 workflows) | `backend/tests`, `frontend/tests`, `frontend/e2e` | complete; Stage 3 adds action-item editing, DOCX content checks and a Windows local-stack suite | none |
| 11-12 | `.env.example`, phased workflow, `/code-review` checkpoints | `.env.example` | complete / **unverifiable** for the original review checkpoints | none |
| 13 | GitHub repo, **private by default**, CI, deployment config | repo `mushahidur-lgtm/meeting-scribe-ai` is **PUBLIC**; CI + Docker/Caddy/deploy workflow present | **partial: visibility differs from the spec** | owner decision (not changed) |
| 14 | Docs incl. Windows commands | README, ARCHITECTURE, SECURITY, `docs/*` | complete; Stage 3 adds `docs/LOCAL-WINDOWS.md` | none |

## Stage 3 additions (Windows local-first)

| Deliverable | Files |
|---|---|
| One-command setup / diagnostics / start / stop / status | `scripts/setup.ps1`, `doctor.ps1`, `start.ps1`, `stop.ps1`, `status.ps1`, `run-service.ps1`, `lib.ps1` |
| Backup / verify / restore | `scripts/backup.ps1`, `backend/app/localdata.py`, `backend/tests/test_localdata.py` |
| Worker liveness + interrupted-job recovery | `backend/app/worker.py`, `config.py` (`worker_requeue_on_start`, heartbeat file) |
| Windows CI | `.github/workflows/ci.yml` job `windows`, `scripts/check-syntax.ps1` |
| Local e2e (auth + cross-origin upload, CORS, loopback binding) | `frontend/playwright.local.config.ts`, `frontend/e2e-local/local.spec.ts` |
