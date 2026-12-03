import io

import pytest
from docx import Document

from app.config import get_settings


@pytest.fixture
def ready(client, transcribed):
    client.post(f"/api/meetings/{transcribed}/summarize", json={})
    return transcribed


def _docx(resp):
    assert resp.status_code == 200
    assert resp.content[:2] == b"PK"  # real zip/OOXML, not a renamed PDF
    return Document(io.BytesIO(resp.content))


def test_transcript_docx(client, ready):
    d = _docx(client.get(f"/api/meetings/{ready}/export/transcript"))
    text = "\n".join(p.text for p in d.paragraphs)
    assert "Speaker 1 — 00:00:00" in text and "review the project timeline" in text


def test_notes_docx_has_action_table_and_footer(client, ready):
    d = _docx(client.get(f"/api/meetings/{ready}/export/notes"))
    assert any(t.rows[0].cells[1].text == "Task" for t in d.tables)
    xml = d.sections[0].footer._element.xml
    assert "PAGE" in xml and "Confidential" in xml
    assert "Weekly Sync" in d.sections[0].header.paragraphs[0].text


def test_combined_docx(client, ready):
    d = _docx(client.get(f"/api/meetings/{ready}/export/combined"))
    text = "\n".join(p.text for p in d.paragraphs)
    assert "Meeting Minutes" in text and "Transcript" in text


def test_export_requires_content(client, uploaded):
    assert client.get(f"/api/meetings/{uploaded['id']}/export/notes").status_code == 409


def test_email_validation(client, ready):
    base = {"subject": "s", "body": "b"}
    assert client.post(f"/api/meetings/{ready}/email", json={**base, "to": ["nope"]}).status_code == 422
    assert client.post(f"/api/meetings/{ready}/email", json={**base, "to": []}).status_code == 422
    assert client.post(f"/api/meetings/{ready}/email", json={**base, "to": ["a@b.co"], "subject": "x\nBcc: e@e.co"}).status_code == 422
    assert (
        client.post(
            f"/api/meetings/{ready}/email", json={**base, "to": ["a@b.co"], "attach_notes": False, "attach_transcript": False}
        ).status_code
        == 422
    )


def test_email_regex_needs_literal_dot():
    from app.schemas import EMAIL_RE

    assert not EMAIL_RE.match("a@bXcc") and not EMAIL_RE.match("Bcc:x@y.zz")
    assert EMAIL_RE.match("a.b+c@mail.example.co.uk")


def test_email_console_backend_logs_without_body(client, ready):
    from app.services.emailer import ConsoleBackend

    ConsoleBackend.sent.clear()
    r = client.post(f"/api/meetings/{ready}/email", json={"to": ["a@b.co"], "cc": ["c@d.co"], "subject": "Hi", "body": "SECRET BODY"})
    assert r.status_code == 200
    msg = ConsoleBackend.sent[0]
    assert len(msg.attachments) == 2 and msg.cc == ["c@d.co"]
    logs = client.get(f"/api/meetings/{ready}/email/logs").json()
    assert {x["recipient"] for x in logs} == {"a@b.co", "c@d.co"}
    assert all("SECRET" not in str(x) for x in logs)


def test_email_defaults(client, ready):
    d = client.get(f"/api/meetings/{ready}/email/defaults").json()
    assert d["subject"].startswith("Meeting Minutes — Weekly Sync — ") and "Hello," in d["body"]


def test_smtp_delivery_with_mock_server(client, ready, monkeypatch):
    from aiosmtpd.controller import Controller

    got = []

    class H:
        async def handle_DATA(self, server, session, envelope):
            got.append(envelope)
            return "250 OK"

    import socket

    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    ctl = Controller(H(), hostname="127.0.0.1", port=port)
    ctl.start()
    try:
        monkeypatch.setenv("EMAIL_BACKEND", "smtp")
        monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
        monkeypatch.setenv("SMTP_PORT", str(port))
        monkeypatch.setenv("SMTP_STARTTLS", "false")
        monkeypatch.setenv("SENDER_EMAIL", "me@example.com")
        get_settings.cache_clear()
        r = client.post(f"/api/meetings/{ready}/email", json={"to": ["a@b.co"], "subject": "Hi", "body": "Body"})
        assert r.status_code == 200, r.text
        assert got and b".docx" in got[0].content and got[0].rcpt_tos == ["a@b.co"]
    finally:
        ctl.stop()


def test_smtp_failure_is_recorded_and_hides_details(client, ready, monkeypatch):
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", "1")
    monkeypatch.setenv("SMTP_PASSWORD", "hunter2-secret")
    monkeypatch.setenv("SENDER_EMAIL", "me@example.com")
    monkeypatch.setenv("SMTP_STARTTLS", "false")
    get_settings.cache_clear()
    r = client.post(f"/api/meetings/{ready}/email", json={"to": ["a@b.co"], "subject": "Hi", "body": "Body"})
    assert r.status_code == 502 and "hunter2" not in r.text
    assert client.get(f"/api/meetings/{ready}/email/logs").json()[0]["delivery_status"] == "failed"


def test_smtp_not_configured_message(client, ready, monkeypatch):
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")
    get_settings.cache_clear()
    r = client.post(f"/api/meetings/{ready}/email", json={"to": ["a@b.co"], "subject": "Hi", "body": "B"})
    assert r.status_code == 502 and "not configured" in r.json()["detail"]
