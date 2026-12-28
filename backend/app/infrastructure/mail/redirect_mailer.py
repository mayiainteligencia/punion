from datetime import datetime

from app.application.ports import InboxMessage, Mailer, SentMessage
from app.domain.template import Attachment


class RedirectMailer:
    """Modo prueba: TODO se manda a una sola dirección de prueba, nunca al prospecto."""
    def __init__(self, inner: Mailer, test_recipient: str): self.inner, self.to = inner, test_recipient

    def check(self) -> None: self.inner.check()

    def send(self, to: str, subject: str, body: str, html: str | None = None, files: list[Attachment] = []) -> SentMessage:
        return self.inner.send(self.to, f'[PRUEBA · iba para {to}] {subject}', body, html, files)

    def fetch_inbox(self, since: datetime) -> list[InboxMessage]: return self.inner.fetch_inbox(since)
