from app.application.ports import CampaignRepo, EventRepo, ProspectRepo
from app.domain.prospect import ProspectStatus as S
from app.domain.rules import strip_quoted

TONES = ('interesado', 'neutral', 'no_interesado')


def mark_reply_tone(event_id: int, tone: str, events: EventRepo, prospects: ProspectRepo) -> None:
    """Tono manual de una respuesta. «No interesado» saca al prospecto de futuros envíos; cambiarlo lo devuelve a «respondió»."""
    e = events.get(event_id)
    if not e or e.type != 'reply':
        raise LookupError('Respuesta no encontrada')
    if tone not in TONES:
        raise ValueError('Tono no válido')
    events.set_tone(event_id, tone)
    prospects.set_status(e.prospect_id, S.NO_INTERESADO if tone == 'no_interesado' else S.RESPONDIO)


def tracking_rows(events: EventRepo, prospects: ProspectRepo, types: tuple[str, ...], limit: int = 200):
    """(evento, prospecto) más recientes primero; descarta eventos huérfanos."""
    por_id = {p.id: p for p in prospects.list()}
    return [(e, por_id[e.prospect_id]) for e in events.recent(types, limit) if e.prospect_id in por_id]


def list_activity(events: EventRepo, prospects: ProspectRepo, campaigns: CampaignRepo, types: tuple[str, ...], limit: int = 200):
    """Cada evento con su contexto: quién es, de qué lista vino, a qué campaña pertenece y qué correo nuestro contestó."""
    nombres = {c.id: c.name for c, _ in campaigns.list()}
    enviado = {}
    for e in reversed(events.recent(('sent',), 100_000)):  # el más reciente gana
        enviado[(e.prospect_id, e.campaign_id)] = e
    out = []
    for e, p in tracking_rows(events, prospects, types, limit):
        s = enviado.get((p.id, e.campaign_id))
        out.append({'event': e, 'prospect': p, 'snippet': strip_quoted(e.snippet) if e.type == 'reply' else e.snippet,
                    'campaign_name': nombres.get(e.campaign_id, ''), 'sent_subject': s.snippet if s else '', 'sent_at': s.occurred_at if s else None})
    return out
