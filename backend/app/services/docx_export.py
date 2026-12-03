"""Editable DOCX generation with python-docx."""

import io
import re
from datetime import datetime

from docx import Document
from docx.document import Document as DocumentT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from ..models import Meeting

_ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def clean(text: object) -> str:
    """Strip characters that are illegal in XML 1.0 (python-docx raises on them)."""
    return _ILLEGAL.sub("", str(text if text is not None else ""))


ACCENT = RGBColor(0x1F, 0x3A, 0x5F)


def fmt_ts(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"


def _field(run, instr: str) -> None:
    for kind, text in (("begin", None), (None, instr), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


def _base(meeting: Meeting, kind: str) -> DocumentT:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"  # type: ignore[attr-defined]
    st.font.size = Pt(11)  # type: ignore[attr-defined]
    for name in ("Heading 1", "Heading 2", "Title"):
        style = doc.styles[name]
        style.font.color.rgb = ACCENT  # type: ignore[attr-defined]
        style.font.name = "Calibri"  # type: ignore[attr-defined]
    sec = doc.sections[0]
    hp = sec.header.paragraphs[0]
    hp.text = clean(f"{meeting.title} — {kind}")
    hp.runs[0].font.size = Pt(9)
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("MeetingScribe AI · Confidential · Page ")
    r.font.size = Pt(9)
    r2 = fp.add_run()
    r2.font.size = Pt(9)
    _field(r2, "PAGE")
    r3 = fp.add_run(" of ")
    r3.font.size = Pt(9)
    r4 = fp.add_run()
    r4.font.size = Pt(9)
    _field(r4, "NUMPAGES")

    doc.add_paragraph(kind, style="Title")
    date = meeting.meeting_date or meeting.created_at
    meta = doc.add_table(rows=0, cols=2)
    meta.style = "Light Grid Accent 1"
    rows = [
        ("Meeting", meeting.title),
        ("Date", date.strftime("%d %B %Y") if date else "Not specified"),
        ("Attendees", ", ".join(meeting.attendees or []) or "Not specified"),
        ("Recording", meeting.original_filename),
    ]
    for k, v in rows:
        c = meta.add_row().cells
        c[0].text, c[1].text = clean(k), clean(v)
    doc.add_paragraph()
    return doc


def _list_section(doc: DocumentT, heading: str, items: list[str], numbered: bool = False) -> None:
    doc.add_heading(heading, level=2)
    if not items:
        doc.add_paragraph("Not specified")
        return
    for it in items:
        doc.add_paragraph(clean(it), style="List Number" if numbered else "List Bullet")


def _add_transcript(doc: DocumentT, meeting: Meeting) -> None:
    doc.add_heading("Transcript", level=1)
    t = meeting.transcript
    if not t or not t.segments:
        doc.add_paragraph("No transcript available.")
        return
    names = t.speakers or {}
    for seg in t.segments:
        spk = seg.get("speaker")
        label = names.get(spk, spk) if spk else "Speaker"
        p = doc.add_paragraph()
        h = p.add_run(clean(f"{label} — {fmt_ts(seg.get('start', 0))}"))
        h.bold = True
        h.font.color.rgb = ACCENT
        p.paragraph_format.space_after = Pt(0)
        body = doc.add_paragraph(clean(seg.get("text", "")))
        if seg.get("uncertain"):
            r = body.add_run("  [uncertain transcription]")
            r.italic = True
            r.font.size = Pt(9)


def _add_notes(doc: DocumentT, meeting: Meeting) -> None:
    s = meeting.summary
    doc.add_heading("Meeting Minutes", level=1)
    if not s:
        doc.add_paragraph("No meeting notes have been generated.")
        return
    doc.add_heading("Overview", level=2)
    doc.add_paragraph(clean(s.overview) or "Not specified")
    doc.add_heading("Executive Summary", level=2)
    doc.add_paragraph(clean(s.executive_summary) or "Not specified")
    if s.detailed_summary:
        doc.add_heading("Detailed Summary", level=2)
        doc.add_paragraph(clean(s.detailed_summary))
    _list_section(doc, "Key Discussion Points", s.discussion_points)
    _list_section(doc, "Decisions", s.decisions)
    doc.add_heading("Action Items", level=2)
    if s.action_items:
        tbl = doc.add_table(rows=1, cols=5)
        tbl.style = "Light Grid Accent 1"
        for i, h in enumerate(("#", "Task", "Assignee", "Deadline", "Status")):
            tbl.rows[0].cells[i].text = h
            tbl.rows[0].cells[i].paragraphs[0].runs[0].bold = True
        for n, a in enumerate(s.action_items, 1):
            c = tbl.add_row().cells
            c[0].text, c[1].text = str(n), clean(a.get("task", ""))
            c[2].text, c[3].text = clean(a.get("assignee", "Not specified")), clean(a.get("deadline", "Not specified"))
            c[4].text = clean(a.get("status", "Open"))
    else:
        doc.add_paragraph("Not specified")
    _list_section(doc, "Outstanding Questions", s.open_questions)
    _list_section(doc, "Risks and Blockers", s.risks)
    _list_section(doc, "Next Steps", s.next_steps, numbered=True)


def _to_bytes(doc: DocumentT) -> bytes:
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_transcript_docx(m: Meeting) -> bytes:
    doc = _base(m, "Meeting Transcript")
    _add_transcript(doc, m)
    return _to_bytes(doc)


def build_notes_docx(m: Meeting) -> bytes:
    doc = _base(m, "Meeting Minutes")
    _add_notes(doc, m)
    return _to_bytes(doc)


def build_combined_docx(m: Meeting) -> bytes:
    doc = _base(m, "Meeting Minutes and Transcript")
    _add_notes(doc, m)
    doc.add_page_break()
    _add_transcript(doc, m)
    return _to_bytes(doc)


def export_filename(m: Meeting, kind: str) -> str:
    from .media import safe_filename

    d = (m.meeting_date or m.created_at or datetime.now()).strftime("%Y-%m-%d")
    return safe_filename(f"{m.title} - {kind} - {d}") + ".docx"
