from datetime import datetime

from app.application.ports import InboxMessage, SentMessage
from app.domain.template import Attachment


class FakeMailer:
    """DRY_RUN y tests: no sale ningún correo; guarda lo que habría enviado."""
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.html: list[str | None] = []
        self.files: list[list[Attachment]] = []
        self.inbox: list[InboxMessage] = []  # los tests lo llenan

    def check(self) -> None: pass

    def send(self, to: str, subject: str, body: str, html: str | None = None, files: list[Attachment] = []) -> SentMessage:
        self.sent.append((to, subject, body))
        self.html.append(html)
        self.files.append(list(files))
        return SentMessage(f'fake-{len(self.sent)}', f'fake-conv-{len(self.sent)}')

    def fetch_inbox(self, since: datetime) -> list[InboxMessage]:
        return [m for m in self.inbox if m.received_at >= since]
