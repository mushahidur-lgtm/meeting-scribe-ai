"""Mock SMTP server for E2E: accepts mail on SMTP_PORT and exposes received messages as JSON over HTTP.
Usage: python tests/mock_smtp.py 8025 8026   (nothing is ever delivered externally)."""

import json
import sys
import threading
from email import message_from_bytes
from http.server import BaseHTTPRequestHandler, HTTPServer

from aiosmtpd.controller import Controller

MESSAGES: list[dict] = []


class Handler:
    async def handle_DATA(self, server, session, envelope):  # noqa: ANN001
        msg = message_from_bytes(envelope.content)
        MESSAGES.append(
            {
                "to": envelope.rcpt_tos,
                "subject": msg["Subject"],
                "attachments": [p.get_filename() for p in msg.walk() if p.get_filename()],
            }
        )
        return "250 OK"


class Http(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/reset":
            MESSAGES.clear()
        body = json.dumps(MESSAGES).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # silence
        pass


if __name__ == "__main__":
    smtp_port, http_port = int(sys.argv[1]), int(sys.argv[2])
    Controller(Handler(), hostname="127.0.0.1", port=smtp_port).start()
    srv = HTTPServer(("127.0.0.1", http_port), Http)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Event().wait()
