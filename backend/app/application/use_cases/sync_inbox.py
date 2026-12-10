from dataclasses import dataclass

from app.application.ports import EventRepo, Mailer, ProspectRepo
from app.domain.email_event import EmailEvent
from app.domain.prospect import ProspectStatus as S
from app.domain.rules import is_bounce, is_unsubscribe, strip_quoted


@dataclass
class SyncResult:
    checked: int = 0
    replies: int = 0
    bounces: int = 0
    ignored: int = 0  # mensajes que no se pudieron asociar con certeza: no cambian nada


def sync_inbox(*, mailer: Mailer, prospects: ProspectRepo, events: EventRepo) -> SyncResult:
    """Lee el inbox desde la última sincronización. Respuesta = misma conversación que un envío nuestro.
    Rebote = mensaje de postmaster/«no se puede entregar» ligado a un envío (conversación o única dirección enviada citada)."""
    r = SyncResult()
    since = events.last_inbound_at() or events.first_sent_at()
    if since is None:  # nunca hemos enviado nada: no hay nada que asociar
        return r
    por_id = {p.id: p for p in prospects.list()}
    for m in mailer.fetch_inbox(since):
        r.checked += 1
        if events.has_message(m.message_id):  # idempotente: el traslape de fechas no duplica
            continue
        sent = events.sent_by_conversation(m.conversation_id) if m.conversation_id else None
        if is_bounce(m.from_address, m.subject):
            p = por_id.get(sent.prospect_id) if sent else _unica_direccion(m.subject + ' ' + m.body, por_id.values())
            if not p:
                r.ignored += 1; continue
            events.add(EmailEvent(p.id, sent.campaign_id if sent else None, 'bounce', m.message_id, m.conversation_id, m.subject[:200], occurred_at=m.received_at))
            if p.status in (S.NUEVO, S.ENVIADO): prospects.set_status(p.id, S.REBOTADO)
            r.bounces += 1
        elif sent and sent.prospect_id in por_id:
            baja = is_unsubscribe(strip_quoted(m.body))  # «BAJA»: queda como no interesado y no se le vuelve a escribir
            events.add(EmailEvent(sent.prospect_id, sent.campaign_id, 'reply', m.message_id, m.conversation_id, strip_quoted(m.body)[:500],
                                  tone='no_interesado' if baja else None, occurred_at=m.received_at))
            if baja: prospects.set_status(sent.prospect_id, S.NO_INTERESADO)
            elif por_id[sent.prospect_id].status in (S.NUEVO, S.ENVIADO, S.REBOTADO): prospects.set_status(sent.prospect_id, S.RESPONDIO)
            r.replies += 1
        else:
            r.ignored += 1
    return r


def _unica_direccion(texto: str, prospectos):
    t = texto.lower()
    hits = [p for p in prospectos if p.status == S.ENVIADO and p.email and p.email.lower() in t]
    return hits[0] if len(hits) == 1 else None
