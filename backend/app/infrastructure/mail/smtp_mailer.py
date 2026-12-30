"""Alternativa simple a Graph: SMTP para enviar + IMAP para leer respuestas, con usuario y contraseña de aplicación.
Funciona con Outlook.com personal, Gmail y Microsoft 365 (si el admin deja SMTP AUTH/IMAP activos).
Hilos: el conversation_id es el Message-ID que generamos; las respuestas lo traen en References/In-Reply-To."""
import imaplib
import re
import smtplib
from datetime import datetime, timezone
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parsedate_to_datetime
from html import unescape

from app.application.ports import InboxMessage, MailerError, SentMessage
from app.domain.template import Attachment


def build_message(frm: str, name: str, to: str, subject: str, body: str, html: str | None, logo: bytes | None, files: list[Attachment] = []) -> tuple[EmailMessage, str]:
    msg = EmailMessage()
    mid = make_msgid(domain=frm.split('@')[-1])
    msg['Message-ID'], msg['Subject'], msg['To'] = mid, subject, to
    msg['From'] = formataddr((name, frm)) if name else frm
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype='html')
        if logo and 'cid:logo' in html:
            msg.get_payload()[1].add_related(logo, 'image', 'png', cid='<logo>', disposition='inline')  # incrustado, se ve sin «mostrar imágenes»
    inline = [f for f in files if html and f.cid and f'cid:{f.cid}' in html]
    for f in inline:
        msg.get_payload()[1].add_related(f.data, *f.mime.split('/'), cid=f'<{f.cid}>', disposition='inline', filename=f.filename)
    for f in files:  # va después: add_attachment convierte el mensaje en multipart/mixed
        if f not in inline:
            msg.add_attachment(f.data, *f.mime.split('/'), filename=f.filename)
    return msg, mid


def _texto(msg) -> str:
    out = []
    for part in msg.walk():
        try:
            if part.get_content_maintype() == 'text':
                t = part.get_content()
                out.append(unescape(re.sub(r'<[^>]+>', ' ', t)) if part.get_content_subtype() == 'html' else t)
            elif part.get_content_type() == 'message/delivery-status':
                out.append(str(part))
        except Exception:  # partes con codificación rara: se ignoran
            continue
    return '\n'.join(out)


def parse_incoming(raw: bytes) -> InboxMessage | None:
    m = message_from_bytes(raw, policy=policy.default)
    mid = (m['Message-ID'] or '').strip()
    if not mid:
        return None
    refs = re.findall(r'<[^>]+>', f"{m['References'] or ''} {m['In-Reply-To'] or ''}")
    try:
        fecha = parsedate_to_datetime(m['Date'])
        fecha = fecha if fecha.tzinfo else fecha.replace(tzinfo=timezone.utc)
    except Exception:
        fecha = datetime.now(timezone.utc)
    # raíz del hilo = nuestro envío (los hilos los empezamos nosotros)
    return InboxMessage(mid, refs[0] if refs else '', str(m.get('From', '')), str(m.get('Subject', '')), _texto(m), fecha)


class SmtpMailer:
    def __init__(self, user: str, password: str, name: str = '', smtp_host: str = 'smtp-mail.outlook.com', smtp_port: int = 587,
                 imap_host: str = 'outlook.office365.com', logo_path: str = ''):
        self.user, self.password, self.name = user, password.replace(' ', ''), name  # Google muestra la clave de aplicación con espacios
        self.smtp_host, self.smtp_port, self.imap_host, self.logo_path = smtp_host, smtp_port, imap_host, logo_path

    def _logo(self) -> bytes | None:
        try:
            return open(self.logo_path, 'rb').read() if self.logo_path else None
        except OSError:
            return None

    def _smtp(self):
        if not self.user or not self.password:
            raise MailerError('Falta SMTP_USER / SMTP_PASSWORD en .env')
        try:
            s = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30)
            s.starttls()
        except (smtplib.SMTPException, OSError) as e:
            raise MailerError(f'No se pudo conectar al servidor SMTP: {e}')
        try:
            s.login(self.user, self.password)
            return s
        except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected):  # Gmail: 535 a AUTH PLAIN y corta la conexión al reintentar con AUTH LOGIN
            raise MailerError('Correo o contraseña de aplicación rechazados (¿usaste la contraseña normal en vez de una de aplicación? '
                              'En Microsoft 365 el administrador también puede tener SMTP AUTH desactivado)')
        except (smtplib.SMTPException, OSError) as e:
            raise MailerError(f'No se pudo conectar al servidor SMTP: {e}')

    def check(self) -> None:
        self._smtp().quit()

    def send(self, to: str, subject: str, body: str, html: str | None = None, files: list[Attachment] = []) -> SentMessage:
        msg, mid = build_message(self.user, self.name, to, subject, body, html, self._logo(), files)
        s = self._smtp()
        try:
            s.send_message(msg)
        except (smtplib.SMTPException, OSError) as e:
            raise MailerError(f'El servidor rechazó el envío: {e}')
        finally:
            try: s.quit()
            except Exception: pass
        return SentMessage(mid, mid)

    def fetch_inbox(self, since: datetime) -> list[InboxMessage]:
        out: list[InboxMessage] = []
        try:
            im = imaplib.IMAP4_SSL(self.imap_host, 993, timeout=30)
            try:
                im.login(self.user, self.password)
                im.select('INBOX', readonly=True)  # solo lectura: no marca nada como leído
                _, data = im.search(None, 'SINCE', since.astimezone(timezone.utc).strftime('%d-%b-%Y'))
                for num in data[0].split()[-300:]:
                    _, parts = im.fetch(num, '(BODY.PEEK[])')
                    m = parse_incoming(parts[0][1]) if parts and isinstance(parts[0], tuple) else None
                    if m and m.received_at >= since:
                        out.append(m)
            finally:
                try: im.logout()
                except Exception: pass
        except (imaplib.IMAP4.error, OSError) as e:
            raise MailerError(f'No se pudo leer el buzón por IMAP: {e}')
        return sorted(out, key=lambda m: m.received_at)
