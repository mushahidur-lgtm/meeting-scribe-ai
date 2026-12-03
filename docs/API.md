# API

Interactive OpenAPI docs: `GET /api/docs` (schema at `/api/openapi.json`). All endpoints except `/api/health` and `/api/auth/*` require the session cookie when `ADMIN_PASSWORD` is set. Errors are `{"detail": "..."}`.

| Method & path | Purpose |
|---|---|
| `POST /api/auth/login` `{password}` / `POST /api/auth/logout` / `GET /api/auth/me` | Session handling |
| `GET /api/health` | Liveness + DB check |
| `GET /api/stats` | Totals for the dashboard |
| `POST /api/meetings/upload` (multipart: `file`, `title`, `meeting_date?`, `description?`, `language?`) | Validate, store, enqueue transcription. `Content-Length` required. 413 too large, 415 wrong type, 422 corrupt |
| `GET /api/meetings?q&status&date_from&date_to&limit&offset` | List + filter |
| `GET /api/meetings/{id}` / `PATCH` / `DELETE` | Read, edit title/date/attendees/description, delete (409 while processing) |
| `POST /api/meetings/{id}/transcribe[?force=true]` | (Re)queue transcription; 409 if running or if it would discard edits without `force` |
| `GET /api/meetings/{id}/status` | `{status, progress, detail}` for polling |
| `GET /PUT /api/meetings/{id}/transcript`, `POST .../transcript/restore` | Read, save edits and speaker names, restore the original |
| `POST /api/meetings/{id}/summarize` `{format}` | `executive`, `detailed`, `brief`, `actions` |
| `GET /PUT /api/meetings/{id}/summary` | Read / save edited notes |
| `GET /api/meetings/{id}/export/{transcript,notes,combined}` | DOCX download |
| `GET /api/meetings/{id}/email/defaults`, `POST .../email`, `GET .../email/logs` | Default subject/body, send, delivery history |
| `GET /PUT /api/settings`, `DELETE /api/data?confirm=DELETE` | Preferences (no secrets) and wipe-all |

Processing states: `uploaded, queued, extracting, transcribing, transcribed, completed, failed`.
