from collections import Counter

from app.application.ports import CampaignRepo, EventRepo, ProspectRepo
from app.domain.prospect import ProspectStatus as S


def get_dashboard(prospects: ProspectRepo, events: EventRepo, campaigns: CampaignRepo) -> dict:
    """Todo sale de datos reales. No hay tasa de apertura: no se rastrean aperturas en v1."""
    ps = prospects.list()
    est = Counter(p.status for p in ps)
    evs = events.recent(('sent', 'reply', 'bounce'), 100_000)
    enviados = sum(e.type == 'sent' for e in evs)
    respondieron = est[S.RESPONDIO] + est[S.NO_INTERESADO]
    contactados = respondieron + est[S.ENVIADO] + est[S.REBOTADO]
    env_c = Counter(e.campaign_id for e in evs if e.type == 'sent')
    res_c = Counter(e.campaign_id for e in evs if e.type == 'reply')
    return {
        'kpis': {
            'prospects': len(ps), 'enviables': est[S.NUEVO], 'enviados': enviados, 'respondieron': respondieron,
            'rebotados': est[S.REBOTADO], 'interesados': sum(e.tone == 'interesado' for e in events.recent(('reply',), 100_000)),
            'tasa_respuesta': round(100 * respondieron / contactados, 1) if contactados else 0.0,
            'tasa_rebote': round(100 * est[S.REBOTADO] / contactados, 1) if contactados else 0.0,
        },
        'estados': [{'estado': k.value, 'n': n} for k, n in est.items()],
        'campanas': [{'name': c.name, 'enviados': env_c[c.id], 'respuestas': res_c[c.id]} for c, _ in campaigns.list() if env_c[c.id]],
    }
