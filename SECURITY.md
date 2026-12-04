# Security

## Threat model
Recordings and transcripts are sensitive business data. We defend against: unauthenticated access, malicious or malformed uploads, path traversal, credential leakage, resource exhaustion, email header injection, and prompt injection through transcript text. Out of scope: a compromised host, a malicious administrator, and multi-tenant isolation (the app has **one shared workspace behind one admin password**, not per-user accounts).

## Data flow and what leaves your server
| Data | Destination |
|---|---|
| Audio/video | Stays on your server (FFmpeg + Faster-Whisper run locally). Model weights are downloaded once from Hugging Face. |
| Transcript text | Sent to the summary provider **only** when you generate notes. `anthropic` and non-local `openai_compatible` endpoints are external services; a local Ollama is not. The Settings page shows a notice when text leaves the server. `fake` sends nothing. |
| Documents | Sent to your SMTP provider only when you press Send. |
Local processing is therefore **not** end-to-end private if an external AI provider is configured.

## Local Windows mode (Stage 3)
* The API and web UI listen on `127.0.0.1` only (`start.ps1` passes `--host 127.0.0.1` / `-H 127.0.0.1`; `next start` would otherwise bind all interfaces). A Playwright test asserts the ports are unreachable on the machine's LAN address.
* CORS allows only `http://localhost:3000` (with credentials, for direct large uploads); other origins, including `127.0.0.1:3000`, receive no CORS headers.
* The admin password is optional locally (`setup.ps1 -SetAdminPassword`); without it anyone able to reach `localhost` on this PC can use the app. Other local users on a shared PC are not isolated: set the password and use BitLocker.
* Scripts read configuration through the app itself and print booleans, never secrets; `stop.ps1` only terminates processes whose recorded PID, creation time and command line match this folder.
* Backups contain the database and recordings only (no `.env`, keys or SMTP passwords) and are **unencrypted**.
* Repository hygiene: the git history was pattern-scanned for credentials (no dedicated scanner run locally; CI runs gitleaks); only placeholder values were found. The commit author name/e-mail is public in the history of the (currently public) repository.

## Controls implemented
* Auth: `ADMIN_PASSWORD` -> signed, httpOnly, SameSite=Lax session cookie (12 h); constant-time compare; failed-login rate limit. Production refuses to start without a strong `SESSION_SECRET` and password, and refuses fake engines.
* Uploads: required `Content-Length` and size cap before buffering, extension **and** magic-byte check, PyAV open + audio-stream check, sanitised names, random storage ids, temp files cleaned up.
* Downloads: DOCX only, generated on demand, `Cache-Control: no-store`, `nosniff`, RFC 5987 filenames. Recordings are not downloadable.
* Secrets: environment only; never returned by any endpoint (tested); never logged. Logs contain exception types and job ids, not transcript text.
* Email: strict address validation, CR/LF rejected in subject and addresses, attachments generated server-side, delivery log stores recipient, subject and status (no body).
* Rate limits: per-client sliding window (client IP honours `TRUSTED_PROXY_HOPS`), plus tighter limits on login, upload, summarise and email.
* Headers: `nosniff`, `Referrer-Policy: no-referrer`; Caddy adds CSP, HSTS, frame denial.
* Retention: `RETENTION_DAYS` purges old meetings and recordings; Settings can delete everything.
* Supply chain: `pip-audit`, `npm audit` and gitleaks run in CI.

## Known limitations
* One shared password; no roles, no audit log, no per-user data separation. Put it behind your SSO/VPN if several teams share a host.
* Rate limiting is in-memory per API process; use the proxy or a shared store when running several API replicas.
* The summary provider can still paraphrase wrongly. The grounding check covers assignees and deadlines, not every sentence. Review notes before sharing.
* Prompt injection via transcript text is mitigated (delimiters, instructions, schema validation), not eliminated.
* SMTP uses STARTTLS or plain SMTP; implicit TLS (port 465) is not supported. Do not disable STARTTLS with credentials on an untrusted network.
* Recordings are stored unencrypted on the volume; use disk-level encryption.
* Whole-body multipart parsing means uploads are spooled to disk once before being moved; keep free disk above the upload cap.
* Interactive API docs at `/api/docs` are public; block them at the proxy if undesired.

## Reporting a vulnerability
Please report privately through GitHub's "Report a vulnerability" (Security tab) on this repository, or email the maintainer listed on the repository profile. Do not open public issues for security problems. Expect an acknowledgement within a few days.
