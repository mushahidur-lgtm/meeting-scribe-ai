# Backlog: original-specification gaps (later stages)

None of these is implemented in Stage 3. Assessments only.

## A. Automatic speaker diarization (pyannote)
* **What it needs:** `pyannote.audio` (+ PyTorch, ~2 GB install on CPU), a Hugging Face account, acceptance of the gated model terms for `pyannote/speaker-diarization-3.1` and its segmentation model, and an access token stored in `backend\.env` (never committed).
* **Performance:** on CPU it is roughly real-time or slower for long meetings and adds ~2-4 GB RAM; a CUDA GPU makes it practical.
* **Privacy:** audio stays local (models are downloaded once). The token is only used for the download.
* **Plan:** optional extra (`requirements-diarization.txt`), `DIARIZATION=pyannote` setting, off by default, merged into segments by overlap. Speaker *labels* would be shown with an "automatic, verify" note, kept distinct from transcription confidence. Manual renaming stays.
* **Decision needed:** whether to accept the heavy optional dependency and the HF token requirement.

## B. Background summarization
Summaries are generated inside the HTTP request (`POST /summarize`). A very long transcript on a slow local model can exceed browser/proxy timeouts. Proposal: reuse the existing `jobs` table (`kind="summarize"`), return `202`, poll `/status`, keep `PUT /summary` and regeneration unchanged. Low risk; moderate frontend work (progress state on the notes page).

## C. Summary factuality
Today only action-item assignees and deadlines are verified against the transcript. Options: (1) require each decision/risk/next-step to carry a transcript quote and drop items whose quote is not a near-substring of the transcript; (2) show the supporting quote beside each item for human review; (3) keep a "reviewed" flag that gates email/export of AI content. Names, commitments and dates must never be generated. A second LLM "judge" pass is not recommended (costs data egress, still fallible). Human review stays mandatory; no check can prove every sentence true.

## D. Rich-text notes
Notes are plain-text fields, which export cleanly to DOCX. A rich-text editor (e.g. Tiptap) would add ~150 KB+ of dependencies and a serialization/DOCX-mapping problem for modest benefit in a single-user tool. Recommendation: do not add unless formatting inside notes is actually needed; Markdown-lite (bold, lists) rendered into DOCX is a cheaper first step.

## E. Email providers
SMTP is implemented and tested against a mock server. Gmail OAuth is **not implemented**; it would be a new `EmailBackend` (`services/emailer.py`) with a Google Cloud OAuth client and token storage (a secret) outside git. Until then Gmail works through SMTP with an app password.

## F. Other gaps found in the audit
* Optional PDF export (spec 5G) is absent.
* Recordings are unencrypted on disk; use BitLocker for at-rest protection.
* `/api/docs` is reachable on localhost without authentication.
