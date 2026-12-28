import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.application.ports import CampaignRepo, EventRepo, Mailer, MailerError, ProspectRepo, TemplateRepo
from app.domain.campaign import Campaign, CampaignStatus
from app.domain.email_event import EmailEvent
from app.domain.prospect import ProspectStatus
from app.domain.rules import Signature, is_sendable, render, render_html


class SendError(ValueError):
    pass


@dataclass
class SendResult:
    sent: int = 0
    remaining: int = 0
    stopped: str = ''  # '' | limite_diario | error: …
    preview: list[tuple[str, str]] = field(default_factory=list)  # (para, asunto) de los primeros envíos


def check_sendable(campaign_id: int, confirm: bool, campaigns: CampaignRepo, mailer: Mailer) -> Campaign:
    """Validaciones síncronas: confirmación explícita, campaña enviable y mailer listo."""
    if not confirm:
        raise SendError('Confirma el envío (confirm: true)')
    c = campaigns.get(campaign_id)
    if not c:
        raise SendError('Campaña no encontrada')
    if c.status == CampaignStatus.ENVIADA or not campaigns.pending_ids(campaign_id):
        raise SendError('La campaña ya fue enviada')
    try:
        mailer.check()
    except MailerError as e:
        raise SendError(str(e))
    return c


def send_campaign(campaign_id: int, *, templates: TemplateRepo, prospects: ProspectRepo, campaigns: CampaignRepo, events: EventRepo,
                  mailer: Mailer, per_day: int, delay: float, persist: bool = True, sleep=time.sleep,
                  signature: Signature | None = None) -> SendResult:
    """Envía los pendientes con límite por 24 h y pausa entre correos.
    persist=False (DRY_RUN / TEST_RECIPIENT): no toca estados ni eventos, para poder repetir la prueba."""
    c = campaigns.get(campaign_id)
    t = templates.get(c.template_id)
    files = templates.files(t.id)
    images = [f.cid for f in files if f.cid]
    por_id = {p.id: p for p in prospects.list()}
    pend = [por_id[i] for i in campaigns.pending_ids(campaign_id) if i in por_id]
    r = SendResult()
    if persist:
        campaigns.set_status(campaign_id, CampaignStatus.ENVIANDO)
    cupo = max(0, per_day - events.count_sent_since(datetime.now(timezone.utc) - timedelta(hours=24))) if persist else per_day
    for i, p in enumerate(pend):
        if not is_sendable(p):  # cambió de estado desde que se creó la campaña
            if persist: campaigns.mark(campaign_id, p.id, 'omitido')
            continue
        if r.sent >= cupo:
            r.stopped = 'limite_diario'
            break
        subject, body = render(t, p)
        try:
            if r.sent and delay: sleep(delay)
            m = mailer.send(p.email, subject, body, render_html(t, p, signature, images) if signature else None, files)
        except MailerError as e:
            r.stopped = f'error: {e}'
            break
        r.sent += 1
        if len(r.preview) < 5: r.preview.append((p.email, subject))
        if persist:
            events.add(EmailEvent(p.id, campaign_id, 'sent', m.message_id, m.conversation_id, subject))
            prospects.set_status(p.id, ProspectStatus.ENVIADO)
            campaigns.mark(campaign_id, p.id, 'enviado')
    r.remaining = len(campaigns.pending_ids(campaign_id)) if persist else len(pend) - r.sent
    if persist:
        done = r.remaining == 0
        campaigns.set_status(campaign_id, CampaignStatus.ENVIADA if done else CampaignStatus.ENVIANDO, datetime.now(timezone.utc) if done else None)
    return r


def send_test(campaign_id: int, to: str, *, templates: TemplateRepo, prospects: ProspectRepo, campaigns: CampaignRepo,
              mailer: Mailer, signature: Signature | None = None) -> str:
    """Manda a `to` el primer correo de la campaña tal como saldría. No registra eventos ni cambia estados."""
    c = campaigns.get(campaign_id)
    if not c:
        raise SendError('Campaña no encontrada')
    if not re.fullmatch(r'\S+@\S+\.\S+', to.strip()):
        raise SendError('Correo de prueba no válido')
    ids = set(campaigns.prospect_ids(campaign_id))
    p = next((x for x in prospects.list() if x.id in ids), None)
    if not p:
        raise SendError('La campaña no tiene prospectos')
    t = templates.get(c.template_id)
    subject, body = render(t, p)
    files = templates.files(t.id)
    try:
        mailer.check()
        mailer.send(to.strip(), f'[PRUEBA] {subject}', body, render_html(t, p, signature, [f.cid for f in files if f.cid]) if signature else None, files)
    except MailerError as e:
        raise SendError(str(e))
    return subject
