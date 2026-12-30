from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import pytest

from app.application.ports import MailerError
from app.infrastructure.mail import smtp_mailer as sm

HTML = '<p>Hola</p><img src="cid:logo">'


def test_build_message_texto_html_y_logo_incrustado():
    msg, mid = sm.build_message('yo@outlook.com', 'Martín', 'a@b.mx', 'Asunto', 'Hola', HTML, b'\x89PNGdata')
    assert msg['Message-ID'] == mid and mid.endswith('@outlook.com>') and 'Martín' in msg['From']
    tipos = [p.get_content_type() for p in msg.walk()]
    assert 'text/plain' in tipos and 'text/html' in tipos and 'image/png' in tipos
    assert [p['Content-ID'] for p in msg.walk() if p.get_content_type() == 'image/png'] == ['<logo>']
    solo, _ = sm.build_message('yo@outlook.com', '', 'a@b.mx', 'S', 'Hola', None, None)
    assert not solo.is_multipart()


def crudo(**h) -> bytes:
    m = EmailMessage(); m.set_content(h.pop('body', 'cuerpo'))
    for k, v in h.items(): m[k.replace('_', '-')] = v
    return bytes(m)


def test_parse_respuesta_usa_raiz_del_hilo():
    m = sm.parse_incoming(crudo(Message_ID='<r1@x>', From='Ana <ana@x.mx>', Subject='Re: Hola', Date='Mon, 02 Jan 2026 10:00:00 +0000',
                                References='<nuestro@outlook.com> <otro@x>', In_Reply_To='<otro@x>', body='Nos interesa'))
    assert m.conversation_id == '<nuestro@outlook.com>' and m.message_id == '<r1@x>' and 'Nos interesa' in m.body and m.received_at.tzinfo
    assert sm.parse_incoming(crudo(From='x@y', Subject='sin id')) is None


def test_parse_rebote_trae_texto():
    m = sm.parse_incoming(crudo(Message_ID='<n@x>', From='MAILER-DAEMON@x.com', Subject='Undeliverable', Date='Mon, 02 Jan 2026 10:00:00 +0000', body='No se entregó a jose@acme.mx'))
    assert 'jose@acme.mx' in m.body and m.conversation_id == ''


class FakeSMTP:
    instancias: list = []
    def __init__(self, *a, **k): self.enviados, self.login_ok = [], None; FakeSMTP.instancias.append(self)
    def starttls(self): pass
    def login(self, u, p):
        if p == 'corta': raise sm.smtplib.SMTPServerDisconnected('Connection unexpectedly closed')  # lo que hace Gmail
        if p != 'bien': raise sm.smtplib.SMTPAuthenticationError(535, b'bad')
    def send_message(self, m): self.enviados.append(m)
    def quit(self): pass


def test_send_y_errores_de_auth(monkeypatch):
    monkeypatch.setattr(sm.smtplib, 'SMTP', FakeSMTP)
    ok = sm.SmtpMailer('yo@outlook.com', 'bien', 'Martín')
    r = ok.send('a@b.mx', 'S', 'texto', HTML)
    assert r.message_id == r.conversation_id and FakeSMTP.instancias[-1].enviados[0]['To'] == 'a@b.mx'
    with pytest.raises(MailerError, match='contraseña de aplicación'):
        sm.SmtpMailer('yo@outlook.com', 'mal').check()
    with pytest.raises(MailerError, match='contraseña de aplicación'):
        sm.SmtpMailer('yo@gmail.com', 'corta').check()
    with pytest.raises(MailerError, match='Falta SMTP_USER'):
        sm.SmtpMailer('', '').check()


class FakeIMAP:
    def __init__(self, *a, **k): pass
    def login(self, u, p): pass
    def select(self, *a, **k): pass
    def search(self, *a): return 'OK', [b'1 2']
    def fetch(self, num, _):
        f = 'Mon, 02 Jan 2026 10:00:00 +0000' if num == b'1' else 'Mon, 02 Jan 2026 12:00:00 +0000'
        return 'OK', [(b'x', crudo(Message_ID=f'<m{num.decode()}@x>', From='a@x', Subject='s', Date=f, References='<nuestro@o>'))]
    def logout(self): pass


def test_fetch_inbox_filtra_por_hora_exacta(monkeypatch):
    monkeypatch.setattr(sm.imaplib, 'IMAP4_SSL', FakeIMAP)
    ms = sm.SmtpMailer('yo@o.com', 'bien').fetch_inbox(datetime(2026, 1, 2, 11, 0, tzinfo=timezone.utc))
    assert [m.message_id for m in ms] == ['<m2@x>']  # IMAP SINCE filtra solo por día; la hora se filtra aquí
