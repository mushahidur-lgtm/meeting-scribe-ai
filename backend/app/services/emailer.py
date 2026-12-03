"""Email service abstraction. SMTP now; a Gmail OAuth backend can implement the same interface later."""

import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from ..config import get_settings


class EmailError(Exception):
    """Safe-to-display delivery failure (never contains credentials)."""


@dataclass
class Attachment:
    filename: str
    content: bytes
    mime: str = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dataclass
class Outgoing:
    to: list[str]
    cc: list[str]
    subject: str
    body: str
    attachments: list[Attachment]


class EmailBackend(Protocol):
    def send(self, msg: Outgoing) -> None: ...


class SmtpBackend:
    def send(self, msg: Outgoing) -> None:
        s = get_settings()
        if not s.smtp_configured:
            raise EmailError("Email delivery is not configured. Download the documents and send them manually.")
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = s.sender_email, ", ".join(msg.to), msg.subject
        if msg.cc:
            m["Cc"] = ", ".join(msg.cc)
        m.set_content(msg.body)
        for a in msg.attachments:
            main, sub = a.mime.split("/", 1)
            m.add_attachment(a.content, maintype=main, subtype=sub, filename=a.filename)
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as srv:
                if s.smtp_starttls:
                    srv.starttls()
                if s.smtp_username:
                    srv.login(s.smtp_username, s.smtp_password)
                srv.send_message(m, to_addrs=msg.to + msg.cc)
        except (smtplib.SMTPException, OSError) as exc:
            raise EmailError(f"Delivery failed ({type(exc).__name__}). Check the SMTP configuration.") from exc


class ConsoleBackend:
    sent: list[Outgoing] = []

    def send(self, msg: Outgoing) -> None:
        ConsoleBackend.sent.append(msg)


def get_backend() -> EmailBackend:
    return ConsoleBackend() if get_settings().email_backend == "console" else SmtpBackend()
