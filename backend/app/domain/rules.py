import re
from dataclasses import dataclass
from html import escape

from .prospect import Prospect, ProspectStatus
from .template import EmailTemplate


def is_sendable(p: Prospect) -> bool:
    return bool(p.email) and p.status == ProspectStatus.NUEVO


BAJA = '\n\n--\nSi no deseas recibir más correos, responde BAJA.'


def render(t: EmailTemplate, p: Prospect) -> tuple[str, str]:
    """Reemplaza {nombre} {empresa} {cargo}; lo desconocido se deja tal cual. El cuerpo siempre lleva la línea de baja."""
    vals = {'nombre': p.first_name, 'empresa': p.company, 'cargo': p.title}
    sub = lambda s: re.sub(r'\{(nombre|empresa|cargo)\}', lambda m: vals[m.group(1)], s)  # noqa: E731
    return sub(t.subject), sub(t.body) + BAJA


_BOUNCE_SUBJECT = ('undeliverable', 'no se puede entregar', 'delivery status notification', 'mail delivery failed',
                   'no entregado', 'returned mail', 'failure notice', 'delivery has failed')


def is_bounce(from_address: str, subject: str) -> bool:
    f, s = from_address.lower(), subject.lower()
    return 'postmaster' in f or 'mailer-daemon' in f or any(k in s for k in _BOUNCE_SUBJECT)


@dataclass
class Signature:
    name: str = ''
    title: str = ''
    phone: str = ''
    url: str = ''
    company: str = 'Power Union'
    logo: bool = True  # el adaptador de correo adjunta el logo como cid:logo


def render_html(t: EmailTemplate, p: Prospect, sig: Signature, images: list[str] = []) -> str:
    """Correo sobrio (casi texto + firma con logo): con estilos en línea y tablas, que es lo que Outlook/Gmail respetan.
    Todo dato de Apollo/plantilla se escapa: un nombre con «<» no rompe ni inyecta HTML."""
    vals = {'nombre': p.first_name, 'empresa': p.company, 'cargo': p.title}
    cuerpo = re.sub(r'\{(nombre|empresa|cargo)\}', lambda m: vals[m.group(1)], t.body)
    parrafos = ''.join(f'<p style="margin:0 0 12px">{escape(x).replace(chr(10), "<br>")}</p>' for x in re.split(r'\n\s*\n', cuerpo.strip()))
    parrafos += ''.join(f'<p style="margin:0 0 12px"><img src="cid:{c}" alt="" width="560" style="display:block;max-width:100%;height:auto;border:0"></p>' for c in images)
    datos = ' · '.join(escape(x) for x in (sig.title, sig.phone) if x)
    firma = (
        '<table cellpadding="0" cellspacing="0" style="margin-top:18px;border-top:2px solid #1E6BFF"><tr>'
        + ('<td style="padding:10px 14px 0 0;vertical-align:middle"><img src="cid:logo" width="110" alt="Power Union" style="display:block;border:0"></td>' if sig.logo else '')
        + '<td style="padding-top:10px;vertical-align:middle;font-size:12px;line-height:1.5;color:#44546a">'
        + (f'<b style="color:#0A1F44;font-size:13px">{escape(sig.name)}</b><br>' if sig.name else '')
        + (f'{datos}<br>' if datos else '')
        + escape(sig.company)
        + (f' · <a href="{escape(sig.url, quote=True)}" style="color:#1E6BFF;text-decoration:none">{escape(re.sub(r"^https?://", "", sig.url))}</a>' if re.match(r'https?://[^/\s]+\.[^/\s]+', sig.url) else '')
        + '</td></tr></table>'
    )
    baja = '<p style="margin:16px 0 0;font-size:11px;color:#8896a8">Si no deseas recibir más correos, responde BAJA.</p>'
    return f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.55;color:#1b1b1b">{parrafos}{firma}{baja}</div>'


def is_unsubscribe(text: str) -> bool:
    """«BAJA» como primera palabra de la respuesta (ignorando cita/saludo no se intenta: solo el caso claro)."""
    t = text.strip().lower().lstrip('"\'¡!., ')
    return bool(re.match(r'baja\b', t))


_CITA = [
    r'_{5,}', r'-{2,}\s*(Original Message|Mensaje original|Forwarded)',
    r'\b(De|From):\s+[^\n]{0,80}?@',            # «De: x@…» de Outlook
    r'\b(El|On)\s.{0,160}?(escribió|wrote):',    # «El mié, 25 nov … escribió:» de Gmail
    r'(?m)^>.*',                                   # líneas citadas con «>»
]


def strip_quoted(text: str) -> str:
    """Se queda solo con lo que la persona escribió: corta en la primera cita del correo original. Idempotente."""
    corte = min([m.start() for pat in _CITA if (m := re.search(pat, text, re.S if pat.startswith(r'\b(El') else 0))] + [len(text)])
    return ' '.join(text[:corte].split())
