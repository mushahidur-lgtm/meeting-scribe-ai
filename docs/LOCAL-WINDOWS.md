# MeetingScribe AI on Windows (local-first)

Everything runs on your PC: FastAPI API, a separate transcription worker (Faster-Whisper + FFmpeg), SQLite, and the Next.js web UI at **http://localhost:3000**. No Docker, VPS, domain or paid hosting is needed, and all services listen on `127.0.0.1` only.

## Prerequisites
| Tool | Version | Install |
|---|---|---|
| Python | 3.12 recommended (3.11-3.13 accepted) | `winget install Python.Python.3.12` (include the `py` launcher) |
| Node.js + npm | 22 or newer | `winget install OpenJS.NodeJS.LTS` |
| Git | optional (updates) | `winget install Git.Git` |
| FFmpeg | optional; a bundled copy (imageio-ffmpeg) is installed by setup | |

~3 GB free disk (dependencies + model) plus room for your recordings.

## Setup (once)
```powershell
git clone https://github.com/mushahidur-lgtm/meeting-scribe-ai.git
cd meeting-scribe-ai
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```
`-ExecutionPolicy Bypass` applies to that one command; your machine policy is not changed. (Alternative: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then run `.\scripts\setup.ps1`.)

Setup checks versions, creates `backend\.venv`, installs backend packages and `npm ci`, and creates `backend\.env` and `frontend\.env.local` **only if missing**. It never overwrites existing configuration, passwords or keys. Options: `-Python <path-to-python.exe>`, `-SetAdminPassword` (optional login password), `-NoInstall`.

## Start / stop / status
```powershell
.\scripts\start.ps1      # opens http://localhost:3000
.\scripts\status.ps1
.\scripts\stop.ps1
```
`start.ps1` opens three PowerShell windows (API, worker, web), waits for real health signals, builds the frontend on first run (a few minutes) and when its API origin or sources change, then opens the browser. `-NoBrowser` skips the browser, `-Rebuild` forces a build. Logs: `logs\api.log`, `worker.log`, `web.log`. Always use **localhost:3000**, not 127.0.0.1:3000: browser uploads go straight to `http://localhost:8000` and CORS allows only that origin.

`stop.ps1` stops only processes it can prove belong to this folder (recorded PID + creation time + command line, their children, and leftover API/web processes of this folder). Other Python/Node programs are never touched. If port 3000 or 8000 is used by another program, `start.ps1` refuses to start and names it. (Advanced: `MS_API_PORT` / `MS_WEB_PORT` change the ports; also set `CORS_ORIGINS` and `NEXT_PUBLIC_API_ORIGIN` accordingly.)

Closing the PC or stopping mid-transcription: the interrupted job returns to the queue the next time the worker starts and runs again from the beginning.

## Diagnostics
```powershell
.\scripts\doctor.ps1                 # add -RequireRunning to fail when services are down
```
Checks Python/venv, packages, Node, frontend deps, configuration (booleans only, **no secrets printed**), FFmpeg, storage permissions, disk space, ports, API health, worker heartbeat and the web proxy. A port being open is not treated as healthy.

## Configuration (`backend\.env`)
Key settings (full list in `.env.example`): `TRANSCRIPTION_ENGINE` (`faster_whisper`), `WHISPER_MODEL` (`tiny|base|small|medium|large-v3`), `WHISPER_DEVICE`/`WHISPER_COMPUTE_TYPE` (`cpu`/`int8`), `SUMMARY_PROVIDER`, `ADMIN_PASSWORD`, `RETENTION_DAYS`, `MAX_UPLOAD_MB`, `CORS_ORIGINS=http://localhost:3000`. Process environment variables override the file. Edit, then `stop.ps1` + `start.ps1`.

### Whisper model downloads
The model is downloaded from Hugging Face **the first time you transcribe** (`base` ~150 MB, `small` ~500 MB, `large-v3` ~3 GB) into `%USERPROFILE%\.cache\huggingface`. Needs internet once; afterwards transcription is offline. Larger models are more accurate but slower; on CPU use `base` or `small`.

### AI summaries
`SUMMARY_PROVIDER=fake` (the default) produces simple placeholder notes for testing. For real notes set one of:
```
SUMMARY_PROVIDER=anthropic
AI_API_KEY=<your key>
AI_MODEL=claude-sonnet-5-5
```
or a local model through an OpenAI-compatible server such as Ollama: `SUMMARY_PROVIDER=openai_compatible`, `AI_BASE_URL=http://localhost:11434/v1`, `AI_MODEL=<model>`.
**Privacy:** with `anthropic` (or any non-local endpoint) the transcript **text** is sent to that provider when you click Generate. Audio is never sent. The Settings page and `start.ps1`/`doctor.ps1` warn when this applies. A local Ollama keeps everything on your PC. Always review AI notes before sharing; the grounding check covers assignees and deadlines only.

### Email (SMTP)
```
EMAIL_BACKEND=smtp
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=...
SMTP_PASSWORD=...
SMTP_STARTTLS=true
SENDER_EMAIL=you@example.com
```
For Gmail use an app password. Gmail OAuth is not implemented (see `docs/BACKLOG.md`). Without SMTP you can still download the DOCX files. Port 465 (implicit TLS) is not supported.

### Optional admin password
`.\scripts\setup.ps1 -SetAdminPassword -NoInstall` stores a password (single-quoted, so `#` and `$` are safe) in `backend\.env`; the web UI then asks for it. Not required for loopback-only personal use.

## Where your data lives
| Data | Location |
|---|---|
| Database (SQLite, WAL) | `backend\storage\meetingscribe.db` |
| Recordings | `backend\storage\recordings\` |
| Temporary files | `backend\storage\tmp\` |
| Backups | `backups\` |
| Logs | `logs\` |
`status.ps1` prints the exact resolved paths.

## Backup and restore
```powershell
.\scripts\backup.ps1                                   # -> backups\meetingscribe-backup-YYYYMMDD-HHMMSS.zip
.\scripts\backup.ps1 -Verify .\backups\<file>.zip
.\scripts\stop.ps1
.\scripts\backup.ps1 -Restore .\backups\<file>.zip     # asks you to type RESTORE
.\scripts\start.ps1
```
* The database is copied with SQLite's online-backup API (a consistent snapshot even in WAL mode, even while the app runs); recordings are included; a manifest with SHA-256 checksums is written and re-verified. Archives are never overwritten.
* Not included: `.env` files, API keys, SMTP passwords, session secret, temp files.
* Restore refuses while the app runs, verifies the archive first, and **moves** (never deletes) the current database and recordings to `backend\storage\pre-restore-<timestamp>\`.
* Verify after restoring: open http://localhost:3000/meetings, check the meeting count, open a transcript and an export. Once happy, delete the `pre-restore-*` folder yourself.
* Copy archives to another drive; a backup on the same disk does not survive disk failure. They are unencrypted.

## Troubleshooting
| Symptom | Fix |
|---|---|
| "running scripts is disabled" | use `powershell -ExecutionPolicy Bypass -File .\scripts\<name>.ps1` |
| "Port 3000 is already in use" | another program holds it (the message names it); close it |
| Upload fails in browser, works via proxy | you opened `127.0.0.1:3000`; use `http://localhost:3000`, check `CORS_ORIGINS` |
| First transcription is slow / stuck at 0% | model download in progress (see `logs\worker.log`) |
| "Python environment not found" | run `setup.ps1` |
| Wrong API after changing `.env.local` | `start.ps1 -Rebuild` |
| Worker shows DOWN | see `logs\worker.log`; `doctor.ps1` |
| Antivirus / controlled folder access blocks writes | allow Python and Node in `backend\storage` |

## Security and privacy notes
* All services bind to `127.0.0.1`; CORS allows only `http://localhost:3000`; cookies are httpOnly, SameSite=Lax.
* Secrets live only in git-ignored `backend\.env` / `frontend\.env.local`; scripts and logs never print them.
* Recordings are stored unencrypted (use BitLocker). Faster-Whisper runs locally and never sends audio anywhere; only the one-time model download uses the internet.
* See `SECURITY.md` for the full threat model and limitations.
