import logging
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import schemas
from ..config import get_settings
from ..db import get_db
from ..models import EmailLog, Meeting, MeetingSummary
from ..security import client_ip, limiter, require_auth
from ..services import docx_export, emailer, jobs, media
from ..services import prefs as prefs_svc
from ..services.summarize import SummarizationError, summarize

log = logging.getLogger("meetingscribe.api")
router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])
CHUNK = 1024 * 1024
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _out(m: Meeting) -> schemas.MeetingOut:
    o = schemas.MeetingOut.model_validate(m)
    o.has_transcript = m.transcript is not None
    o.has_summary = m.summary is not None
    return o


def _get(db: Session, mid: str) -> Meeting:
    m = db.get(Meeting, mid)
    if not m:
        raise HTTPException(404, "Meeting not found")
    return m


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    total, dur = db.execute(select(func.count(Meeting.id), func.coalesce(func.sum(Meeting.recording_duration), 0))).one()
    by = dict(db.execute(select(Meeting.processing_status, func.count()).group_by(Meeting.processing_status)).all())
    return {"total_meetings": total, "total_duration": dur, "by_status": by}


@router.post("/meetings/upload", status_code=201)
async def upload(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(..., max_length=200),
    meeting_date: datetime | None = Form(None),
    description: str | None = Form(None, max_length=5000),
    language: str | None = Form(None, max_length=8),
    auto_transcribe: bool = Form(True),
    db: Session = Depends(get_db),
):
    s = get_settings()
    if not title.strip():
        raise HTTPException(422, "Enter a meeting title.")
    limiter.check(f"upload:{client_ip(request)}", 20)
    pf = prefs_svc.load(db)
    limit = pf.max_upload_mb * 1024 * 1024
    clen = request.headers.get("content-length")
    if clen and clen.isdigit() and int(clen) > limit + 1024 * 1024:
        raise HTTPException(413, f"File exceeds the {pf.max_upload_mb} MB limit.")
    original = media.safe_filename(file.filename or "recording")
    s.tmp_dir.mkdir(parents=True, exist_ok=True)
    s.uploads_dir.mkdir(parents=True, exist_ok=True)
    tmp = s.tmp_dir / f"up-{uuid.uuid4().hex}"
    size = 0
    try:
        with tmp.open("wb") as out:
            first = await file.read(CHUNK)
            try:
                media.validate_signature(original, first[:64])
            except media.MediaError as exc:
                raise HTTPException(415, str(exc)) from exc
            chunk = first
            while chunk:
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"File exceeds the {pf.max_upload_mb} MB limit.")
                out.write(chunk)
                chunk = await file.read(CHUNK)
        if size == 0:
            raise HTTPException(400, "The uploaded file is empty.")
        try:
            duration = await run_in_threadpool(media.probe, tmp)
        except media.MediaError as exc:
            raise HTTPException(422, str(exc)) from exc
        mid = uuid.uuid4().hex
        rel = Path("recordings") / f"{mid}{Path(original).suffix.lower()}"
        shutil.move(str(tmp), str(s.storage_dir / rel))
    finally:
        tmp.unlink(missing_ok=True)
    m = Meeting(
        id=mid,
        title=title.strip(),
        original_filename=original,
        recording_path=rel.as_posix(),
        recording_duration=duration,
        meeting_date=meeting_date,
        description=description,
        language=(language if language and language != "auto" else (pf.language if pf.language != "auto" else None)),
    )
    db.add(m)
    db.commit()
    if auto_transcribe:
        jobs.enqueue(db, m)
    return _out(m)


@router.get("/meetings")
def list_meetings(
    q: str | None = None,
    status: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Meeting)
    if q:
        like = f"%{q.strip()[:100]}%"
        stmt = stmt.where(or_(Meeting.title.ilike(like), Meeting.original_filename.ilike(like)))
    if status:
        stmt = stmt.where(Meeting.processing_status == status)
    when = func.coalesce(Meeting.meeting_date, Meeting.created_at)
    if date_from:
        stmt = stmt.where(when >= date_from)
    if date_to:
        stmt = stmt.where(when <= date_to)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Meeting.created_at.desc()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [_out(m) for m in rows]}


@router.get("/meetings/{mid}")
def get_meeting(mid: str, db: Session = Depends(get_db)):
    return _out(_get(db, mid))


@router.patch("/meetings/{mid}")
def patch_meeting(mid: str, body: schemas.MeetingPatch, db: Session = Depends(get_db)):
    m = _get(db, mid)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None or k in ("meeting_date", "description"):
            setattr(m, k, v)
    db.commit()
    return _out(m)


@router.delete("/meetings/{mid}", status_code=204)
def delete_meeting(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if m.processing_status in ("queued", "extracting", "transcribing"):
        raise HTTPException(409, "Cannot delete while the recording is being processed.")
    jobs.delete_meeting(db, m)
    return Response(status_code=204)


@router.post("/meetings/{mid}/transcribe", status_code=202)
def transcribe(mid: str, force: bool = False, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if m.processing_status in ("queued", "extracting", "transcribing"):
        raise HTTPException(409, "Already processing.")
    if m.transcript is not None and m.transcript.edited and not force:
        raise HTTPException(409, "This transcript has edits that re-transcribing would discard. Retry with force=true to replace it.")
    jobs.enqueue(db, m)
    return _out(m)


@router.get("/meetings/{mid}/status")
def status(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    return {"id": m.id, "status": m.processing_status, "progress": m.progress, "detail": m.status_detail}


def _tr_out(m: Meeting) -> schemas.TranscriptOut:
    t = m.transcript
    if not t:
        raise HTTPException(404, "No transcript yet")
    return schemas.TranscriptOut(
        meeting_id=m.id,
        full_text=t.full_text,
        segments=t.segments,
        speakers=t.speakers,
        language=t.language,
        diarization=t.diarization,
        model_name=t.model_name,
        edited=bool(t.edited),
    )


@router.get("/meetings/{mid}/transcript")
def get_transcript(mid: str, db: Session = Depends(get_db)):
    return _tr_out(_get(db, mid))


@router.put("/meetings/{mid}/transcript")
def put_transcript(mid: str, body: schemas.TranscriptIn, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if not m.transcript:
        raise HTTPException(404, "No transcript yet")
    t = m.transcript
    t.segments = [s.model_dump() for s in body.segments]
    t.speakers = body.speakers
    t.full_text = "\n".join(s.text for s in body.segments)
    t.edited = 1
    db.commit()
    return _tr_out(m)


@router.post("/meetings/{mid}/transcript/restore")
def restore_transcript(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if not m.transcript:
        raise HTTPException(404, "No transcript yet")
    t = m.transcript
    t.segments = [dict(s) for s in t.original_segments]
    t.full_text = "\n".join(s["text"] for s in t.segments)
    t.edited = 0
    db.commit()
    return _tr_out(m)


def _transcript_for_llm(m: Meeting) -> tuple[str, list[str]]:
    t = m.transcript
    assert t is not None  # callers check for a transcript first
    names = t.speakers or {}
    lines = []
    for s in t.segments:
        who = names.get(s.get("speaker") or "", s.get("speaker") or "Speaker")
        lines.append(f"[{docx_export.fmt_ts(s['start'])}] {who}: {s['text']}")
    return "\n".join(lines), list(names.values())


def _sum_out(s: MeetingSummary) -> schemas.SummaryIO:
    return schemas.SummaryIO.model_validate(s)


@router.post("/meetings/{mid}/summarize")
def make_summary(mid: str, body: schemas.SummarizeIn, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"sum:{client_ip(request)}", 10)
    m = _get(db, mid)
    if not m.transcript:
        raise HTTPException(409, "Transcribe the recording first.")
    text, speakers = _transcript_for_llm(m)
    try:
        data, provider = summarize(text, body.format, m.title, m.attendees or [], speakers)
    except SummarizationError as exc:
        raise HTTPException(502, str(exc)) from exc
    s = m.summary or MeetingSummary(meeting_id=m.id)
    s.format, s.provider = body.format, provider
    for f in (
        "overview",
        "executive_summary",
        "detailed_summary",
        "discussion_points",
        "decisions",
        "open_questions",
        "risks",
        "next_steps",
    ):
        setattr(s, f, getattr(data, f))
    s.action_items = [a.model_dump() for a in data.action_items]
    db.add(s)
    if m.processing_status == "transcribed":
        m.processing_status = "completed"
    db.commit()
    return _sum_out(s)


@router.get("/meetings/{mid}/summary")
def get_summary(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if not m.summary:
        raise HTTPException(404, "No summary yet")
    return _sum_out(m.summary)


@router.put("/meetings/{mid}/summary")
def put_summary(mid: str, body: schemas.SummaryIO, db: Session = Depends(get_db)):
    m = _get(db, mid)
    s = m.summary or MeetingSummary(meeting_id=m.id)
    for k, v in body.model_dump(exclude={"provider", "format"}).items():
        setattr(s, k, v)
    s.format = body.format
    db.add(s)
    db.commit()
    return _sum_out(s)


def _docx_response(data: bytes, filename: str) -> Response:
    return Response(
        data,
        media_type=DOCX_MIME,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/meetings/{mid}/export/transcript")
def export_transcript(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if not m.transcript:
        raise HTTPException(409, "No transcript to export.")
    return _docx_response(docx_export.build_transcript_docx(m), docx_export.export_filename(m, "Transcript"))


@router.get("/meetings/{mid}/export/notes")
def export_notes(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if not m.summary:
        raise HTTPException(409, "No meeting notes to export. Generate a summary first.")
    return _docx_response(docx_export.build_notes_docx(m), docx_export.export_filename(m, "Meeting Minutes"))


@router.get("/meetings/{mid}/export/combined")
def export_combined(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    if not m.transcript and not m.summary:
        raise HTTPException(409, "Nothing to export yet.")
    return _docx_response(docx_export.build_combined_docx(m), docx_export.export_filename(m, "Minutes and Transcript"))


@router.get("/meetings/{mid}/email/defaults")
def email_defaults(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    d = (m.meeting_date or m.created_at).strftime("%d %B %Y")
    sig = prefs_svc.load(db).email_signature
    body = (
        "Hello,\n\nPlease find attached the transcript and meeting notes from our meeting.\n\n"
        "The documents include:\n- Meeting summary\n- Key discussion points\n- Decisions made\n"
        "- Action items and next steps\n- Full meeting transcript\n\nRegards" + (f"\n{sig}" if sig else "")
    )
    return {
        "subject": f"Meeting Minutes — {m.title} — {d}",
        "body": body,
        "delivery_configured": get_settings().smtp_configured or get_settings().email_backend == "console",
        "has_transcript": m.transcript is not None,
        "has_notes": m.summary is not None,
    }


@router.post("/meetings/{mid}/email")
def send_email(mid: str, body: schemas.EmailIn, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"mail:{client_ip(request)}", 10)
    m = _get(db, mid)
    if not (body.attach_transcript or body.attach_notes):
        raise HTTPException(422, "Select at least one attachment.")
    atts = []
    if body.attach_transcript:
        if not m.transcript:
            raise HTTPException(409, "No transcript to attach.")
        atts.append(emailer.Attachment(docx_export.export_filename(m, "Transcript"), docx_export.build_transcript_docx(m)))
    if body.attach_notes:
        if not m.summary:
            raise HTTPException(409, "No meeting notes to attach. Generate a summary first.")
        atts.append(emailer.Attachment(docx_export.export_filename(m, "Meeting Minutes"), docx_export.build_notes_docx(m)))
    error = None
    try:
        emailer.get_backend().send(emailer.Outgoing(body.to, body.cc, body.subject, body.body, atts))
    except emailer.EmailError as exc:
        error = str(exc)
    for r in body.to + body.cc:  # log metadata only: no body, no attachments
        db.add(
            EmailLog(meeting_id=m.id, recipient=r, subject=body.subject[:300], delivery_status="failed" if error else "sent", error=error)
        )
    db.commit()
    if error:
        raise HTTPException(502, error)
    return {"status": "sent", "recipients": len(body.to) + len(body.cc)}


@router.get("/meetings/{mid}/email/logs")
def email_logs(mid: str, db: Session = Depends(get_db)):
    m = _get(db, mid)
    return [schemas.EmailLogOut.model_validate(x) for x in sorted(m.email_logs, key=lambda e: e.sent_at, reverse=True)]
