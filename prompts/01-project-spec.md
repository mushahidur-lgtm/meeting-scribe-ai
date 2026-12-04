# Prompt 1: Project specification (original request)

Project: MeetingScribe AI — AI-Powered Video-to-Meeting Notes Application

## 1. Project Overview
Build a modern, production-quality web application that accepts video and audio recordings and automatically generates:

1. Full conversation transcripts.
2. Speaker identification and timestamps.
3. AI-generated meeting summaries.
4. Structured meeting minutes.
5. Action items, decisions, and next steps.
6. Downloadable, editable Microsoft Word documents.
7. Email-ready meeting reports and transcript attachments.

The application should provide a polished professional experience suitable for personal and business use.
The application must be web-accessible, with a self-hosted/local transcription engine rather than requiring paid transcription API calls.
Claude Code is the development environment, not necessarily the AI engine used by the finished application.

## 2. Mandatory Claude Code Skills and Development Tools
You MUST use the following capabilities throughout development.

### A. Frontend Design — `/frontend-design`
Use the `/frontend-design` skill before implementing the frontend.
* Read and follow the installed frontend-design skill instructions.
* Establish a consistent visual design system.
* Design the dashboard, upload workflow, transcript editor, meeting notes editor, email interface, and settings pages.
* Create a polished, professional SaaS application rather than a generic template.
* Pay attention to typography, spacing, hierarchy, colour, responsiveness, accessibility, loading states, error states, and interaction details.
* Use reusable components and consistent design tokens.
* Review the visual consistency of all pages before considering the frontend complete.
Do not skip the skill and do not substitute a basic default component-library layout for proper design work.

### B. Code Review — `/code-review`
Use `/code-review` throughout development, not only at the end.
Mandatory review checkpoints:
1. After initial architecture and project setup.
2. After backend and transcription implementation.
3. After frontend and AI summarization implementation.
4. After Word export and email implementation.
5. Before final GitHub deployment.

At each checkpoint:
* Identify bugs and potential regressions.
* Review architecture and maintainability.
* Review security and privacy implications.
* Review error handling.
* Review performance and resource usage.
* Check for duplicated or unnecessary code.
* Check for incomplete implementations and misleading success states.
* Fix identified issues before proceeding.
Do not simply generate a review report. Implement fixes for confirmed issues and rerun relevant tests.

### C. Playwright — Mandatory Browser Testing
Use Playwright for browser-based end-to-end testing. Install and configure `@playwright/test` where appropriate.
Use Playwright to: launch the actual application; navigate between pages; test responsive layouts; test user interactions; test form validation; test file upload interfaces; test transcript editing; test summary editing; test Word document downloads; test email composition; test processing states and error handling.
Create automated Playwright test suites for critical workflows. Include screenshots for important pages and failed tests where useful.
Do not consider the frontend complete based only on unit tests or static code inspection.
The Playwright suite must run against the real application with mocked external AI and SMTP services where appropriate.

### D. Tool Execution Rules
Before starting: inspect available Claude Code skills; identify whether `/frontend-design`, `/code-review`, and Playwright are available; use the required slash skills explicitly; if a skill is missing, investigate the installed environment and report the limitation rather than claiming it was used; do not silently skip mandatory development tools.

## 3. Technology Stack
Frontend: Next.js, React, TypeScript, Tailwind CSS, shadcn/ui, Lucide icons.
Backend: Python 3.11+, FastAPI, Pydantic, SQLAlchemy.
Processing: FFmpeg for extracting audio from video; Faster-Whisper for self-hosted/local transcription; optional WhisperX/pyannote integration for speaker diarization; configurable AI summarization provider; background processing for long recordings.
Storage: SQLite for initial development; local filesystem storage for uploaded recordings; architecture should support PostgreSQL and object storage later.
Document Generation: python-docx for Word document generation; optional PDF export.
Email: SMTP-based email delivery initially; manual email-ready document download; an email service abstraction that supports Gmail OAuth integration later; never hardcode email credentials.
Testing: Pytest, Playwright, frontend component tests, backend API integration tests.

## 4. Application Deployment Architecture
The application should be web-accessible. Transcription must use a self-hosted Faster-Whisper engine rather than requiring a paid transcription API.
Important architectural considerations:
* The web application must communicate with the backend transcription service.
* Do not assume that a browser running on a remote user's computer can directly access the application's server-side Whisper installation.
* For a hosted deployment, transcription runs on the server or a dedicated self-hosted worker.
* Document CPU, RAM, GPU, and storage requirements.
* Support CPU-based transcription as a baseline.
* Allow optional GPU acceleration.
* Provide configurable transcription models.
* Avoid running long transcription jobs inside normal HTTP requests.

The deployment architecture must separate: 1. Frontend hosting. 2. FastAPI backend. 3. Transcription worker. 4. Database. 5. File storage.
Create deployment configurations that can support a suitable hosting provider. Do not pretend GitHub Pages can host the complete Next.js/FastAPI/Whisper application.

## 5. Application Pages
### A. Dashboard
Total meetings processed; total recording duration; recent meetings; processing status; quick upload button; search meetings; filter by date and processing status. Each meeting displays: title, original filename, recording duration, upload date, processing status, summary availability.

### B. Upload Recording
Drag-and-drop upload. Supported formats: MP4, MOV, AVI, MKV, MP3, WAV, M4A, WebM.
Validate file types and sizes; display upload progress; allow a meeting title; optional meeting date and description; show processing progress; handle invalid and corrupted files gracefully.

### C. Transcription Engine
Extract audio using FFmpeg and process it using Faster-Whisper. Generate complete transcripts; include timestamps; support multiple languages; allow language auto-detection; support configurable transcription models; preserve paragraph and sentence structure; integrate speaker diarization when available; allow users to rename speakers.
Example:
Speaker 1 — 00:00:12 "We need to review the project timeline before the next release."
Speaker 2 — 00:00:19 "I agree. The development team should provide an updated estimate."
Important: do not invent dialogue; preserve the original meaning; indicate uncertain transcription segments where possible; clearly distinguish speaker identification confidence from transcription accuracy; handle processing failures and allow users to retry; provide meaningful processing progress.

### D. AI Meeting Summary
Once transcription is complete, generate structured meeting notes: 1. Meeting overview. 2. Executive summary. 3. Key discussion points. 4. Important decisions. 5. Action items. 6. Outstanding questions. 7. Risks and blockers. 8. Next steps.
Action items include: task description; assigned person, if explicitly identifiable; deadline, if explicitly mentioned; status.
Never invent names, decisions, deadlines, or commitments. If information is missing, mark it as "Not specified."
Provide multiple summary formats: executive summary; detailed meeting minutes; brief summary; action items only. Allow users to regenerate summaries with different formats.
Use a configurable LLM provider for summarization. Keep the provider separate from the transcription engine.

### E. Transcript Editor
Dedicated transcript page: editable transcript; speaker labels; timestamps; search within transcript; copy transcript; download transcript; regenerate summary; save changes. Keep the original transcription available so users can recover the original text.

### F. Meeting Notes Editor
Allow editing of: meeting title; date; attendees; executive summary; discussion points; decisions; action items; next steps. Support rich-text editing where practical.

### G. Word Document Export
Implement DOCX generation using python-docx. Separate export options: 1. Full transcript. 2. Meeting minutes. 3. Combined transcript and meeting minutes.
Formatting: professional title page or header; meeting title and date; consistent headings; speaker names; timestamps; numbered action items; tables where appropriate; page numbers; footer. Clean business-document formatting.
Generate actual editable DOCX files, not PDFs renamed as Word documents. Test the generated documents to verify that they are valid DOCX files and contain the expected content.

### H. Email Integration
Users can: enter recipient email addresses; add CC recipients; edit the email subject; edit the email message; select transcript attachment; select meeting notes attachment; select both attachments; send the email.
Generate a professional default email message. Example subject: `Meeting Minutes — [Meeting Title] — [Meeting Date]`
Email body:
Hello,
Please find attached the transcript and meeting notes from our meeting.
The documents include:
* Meeting summary.
* Key discussion points.
* Decisions made.
* Action items and next steps.
* Full meeting transcript.
Regards

Before sending: display a confirmation screen; validate recipient addresses; confirm selected attachments; handle email delivery failures; never expose SMTP credentials or API keys; record email delivery status without storing unnecessary sensitive content.
Provide manual email-ready document downloads even when direct email delivery is not configured.

### I. Settings
AI summarization provider; AI model; transcription model; language preferences; default summary format; email configuration; maximum upload size; recording retention; data deletion; application preferences. Never expose secrets in the frontend.

## 6. UI/UX Requirements
Build a polished, responsive SaaS-style application. Use `/frontend-design` to guide the design.
Clean, modern interface; professional business-oriented design; light theme initially; optional dark mode; consistent typography; subtle animations; accessible controls; responsive desktop and tablet layouts.
Navigation: Dashboard, Upload Recording, Meetings, Settings.
Reusable components and a consistent design system. Include: skeleton loading states; empty states; processing indicators; error messages; confirmation dialogs; toast notifications; form validation; accessible keyboard navigation.
Do not leave placeholder buttons or non-functional interfaces in the final application.

## 7. Data Model
Meeting: id, title, original_filename, recording_path, recording_duration, meeting_date, description, language, processing_status, created_at, updated_at.
Transcript: id, meeting_id, full_text, segments, speakers, language, created_at.
MeetingSummary: id, meeting_id, executive_summary, detailed_summary, discussion_points, decisions, action_items, open_questions, next_steps, created_at, updated_at.
EmailLog: id, meeting_id, recipient, subject, sent_at, delivery_status.
Design relationships and migrations appropriately.

## 8. API Design
POST /api/meetings/upload · GET /api/meetings · GET /api/meetings/{id} · DELETE /api/meetings/{id} · POST /api/meetings/{id}/transcribe · GET /api/meetings/{id}/transcript · PUT /api/meetings/{id}/transcript · POST /api/meetings/{id}/summarize · GET /api/meetings/{id}/summary · PUT /api/meetings/{id}/summary · GET /api/meetings/{id}/export/transcript · GET /api/meetings/{id}/export/notes · GET /api/meetings/{id}/export/combined · POST /api/meetings/{id}/email · GET /api/meetings/{id}/status
Use background processing and status polling for long-running jobs. Implement appropriate API validation, error responses, and request limits.

## 9. Security and Privacy
Treat uploaded recordings and transcripts as sensitive business information. Implement: file type validation using file signatures, not just extensions; file size restrictions; secure filename handling; protection against path traversal; secure temporary file management; input validation; environment-based secrets; no API keys in frontend code; no logging of transcript contents or sensitive credentials; secure file download endpoints; automatic cleanup of temporary files; configurable retention and deletion of recordings; protection against unauthorized access; safe handling of malformed media files; rate limiting where appropriate; dependency vulnerability checks.
Do not claim that local processing is completely private if an external AI API is used. Clearly communicate which services receive uploaded data.
Create a SECURITY.md documenting: threat model; data flow; file upload risks; credential management; privacy considerations; known limitations; security reporting process.

## 10. Testing Strategy — Mandatory
Testing is a release requirement.
Backend tests (Pytest): API endpoints; database operations; file upload validation; file deletion; transcription workflow; summary generation; DOCX generation; email validation and delivery; authentication and authorization where implemented; error handling; security controls.
Frontend tests: dashboard components; upload components; transcript editor; summary editor; email composition; validation states; loading and error states.
Playwright end-to-end tests for these workflows:
1. Open the application and load the dashboard. 2. Navigate to the upload page. 3. Upload a valid test recording. 4. Verify invalid uploads are rejected. 5. Verify processing status is displayed. 6. Verify a completed transcript can be displayed. 7. Verify speaker names and timestamps are visible. 8. Edit and save transcript text. 9. Generate and view a meeting summary. 10. Edit and save meeting notes. 11. Export the transcript as DOCX. 12. Export meeting notes as DOCX. 13. Export a combined DOCX. 14. Open the email composition screen. 15. Validate recipient addresses. 16. Verify attachment selection. 17. Test email sending using a mocked SMTP service. 18. Verify previous meetings appear in meeting history. 19. Delete a meeting and verify associated data is removed. 20. Verify responsive behaviour at desktop and tablet widths.
Use controlled test data and mocked external integrations where appropriate. Do not send actual emails during automated tests. Save Playwright screenshots and traces for failures where useful. The test suite must be executable using documented commands.

## 11. Configuration
Create a .env.example file with configurable settings for: transcription model; AI provider; AI API key; AI model name; maximum upload size; file retention period; SMTP host, port, username, password; sender email; application environment; database URL; storage location. Never commit actual credentials.

## 12. Development Workflow
Do not attempt to build everything in one pass. First inspect the existing repository and its structure. Then follow this sequence.
* Phase 1: Architecture and project setup — inspect repository and environment; inspect available skills and tools; explicitly invoke `/frontend-design` and `/code-review`; establish architecture; create frontend and backend; configure development environment; implement database models; implement basic dashboard; establish test infrastructure; run the first code review.
* Phase 2: File processing — upload; FFmpeg; Faster-Whisper; background jobs; processing status; test long-running job handling; run Pytest; run `/code-review`.
* Phase 3: AI features — configurable summarization provider; structured meeting notes; transcript and notes editors; validate factual fidelity of summaries; run relevant tests; run `/code-review`.
* Phase 4: Frontend completion — dashboard, upload, transcript editor, meeting notes, email composition, settings; review all pages against `/frontend-design`; run Playwright; fix visual and functional issues.
* Phase 5: Document generation — Word exports; combined document; validate DOCX files; run automated tests.
* Phase 6: Email — composition; attachments; sending and error handling; test delivery with mocked SMTP; run `/code-review`.
* Phase 7: Full application verification — run all backend, frontend and Playwright tests; linting and formatting; type checking; dependency security checks; production build; review application security; fix confirmed problems; run `/code-review` one final time.
Do not proceed to GitHub deployment with failing critical tests, exposed secrets, broken builds, or known critical security vulnerabilities.

## 13. GitHub Repository and Deployment — Mandatory
After the application has been implemented, tested, and reviewed, publish the completed code to GitHub. This is a required deliverable, not an optional suggestion.
A. Repository inspection: check whether the directory is a Git repository; inspect remotes, branches and uncommitted changes; identify whether a GitHub repository already exists; inspect `gh auth status`. Never overwrite an existing repository or unrelated remote.
B. GitHub repository: use an existing repository if clearly intended; otherwise create `meeting-scribe-ai`, private by default, under the authenticated account. Do not make it public without explicit authorization. If authentication is unavailable, explain the exact step required.
C. Git workflow: review all changed files; check for accidental credentials; check `.env`, local databases, uploads, temporary files, model files and build artifacts; verify `.gitignore`; run a secret scan; run the full test suite; confirm the production build. Create meaningful commits; push; verify the remote; never force-push; never overwrite unrelated user changes; never include real credentials, API keys, SMTP passwords or private recordings.
D. GitHub Actions: frontend installation and linting; type checking; production build; backend dependency installation; Pytest; Playwright; security and dependency checks. Trigger on pull requests and pushes to main. Use GitHub Actions secrets for deployment credentials.
E. Deployment configuration: production Dockerfiles; Docker Compose; production environment variable documentation; health-check endpoints; deployment documentation; GitHub Actions deployment workflow templates. Select a compatible hosting configuration for the Next.js frontend, FastAPI API, dedicated transcription worker, database and recording storage. Do not assume GitHub Pages is sufficient. Do not invent hosting credentials or claim a production deployment succeeded without verifying it. If hosting credentials or accounts are unavailable: complete and push the repository, prepare the deployment configuration, document the remaining steps, and clearly distinguish GitHub publication from live application hosting.
F. Final GitHub verification: verify the repository URL, latest commit, expected source files, workflow files, README installation instructions, and that no secrets were committed. Provide the repository URL and deployment status in the final report.

## 14. Documentation
README.md, ARCHITECTURE.md, SECURITY.md, .env.example, API documentation, local installation instructions, deployment instructions, testing instructions, GitHub Actions documentation. Document hardware requirements for local transcription and explain available model sizes. Include exact commands for Windows PowerShell where practical.

## 15. Final Acceptance Criteria
A user can: 1. Upload a video recording. 2. Process it into a transcript. 3. Identify speakers where diarization is enabled. 4. View and edit the transcript. 5. Generate AI meeting notes. 6. Edit the generated notes. 7. Download a transcript as an editable Word document. 8. Download meeting minutes as an editable Word document. 9. Download a combined document. 10. Email the transcript and notes as attachments. 11. Access previous meetings from the dashboard. 12. Delete recordings and associated meeting data. 13. Use a responsive web interface. 14. Run automated Playwright end-to-end tests. 15. Pass the required backend and frontend test suites. 16. Access the source code through GitHub. 17. See successful GitHub Actions validation.

## 16. Final Instructions to Claude Code
Work autonomously through the phases without asking for unnecessary approval between routine implementation steps. Prioritize maintainability, privacy, security, usability, and accurate transcription over unnecessary complexity.
Important: do not skip `/frontend-design`; do not skip `/code-review`; do not skip Playwright testing; do not claim tests passed unless they were executed; do not claim a feature is complete unless it is implemented; do not commit secrets or private recordings; do not force-push; do not claim live hosting is complete if only the source code was pushed to GitHub.
Start by inspecting the existing repository, available skills, and development environment. Present the architecture and implementation plan, identify technical risks, and then proceed with implementation. Complete the project, verify it, and publish the finished source code to GitHub.
At the end, provide a release report containing: implemented features; architecture and technology stack; skills and tools used; test results; Playwright test results; code review findings and fixes; GitHub repository URL; latest commit hash; GitHub Actions status; live deployment URL, if successfully deployed; any remaining setup requirements.
