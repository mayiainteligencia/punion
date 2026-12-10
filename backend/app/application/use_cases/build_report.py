from app.application.ports import EventRepo, ProspectRepo, ReportWriter
from app.domain.prospect import ProspectStatus as S

SLUGS = {'respondieron': 'Respondieron', 'sin-respuesta': 'Sin respuesta', 'completo': 'Completo'}
ETIQUETA = {S.NUEVO: 'Sin enviar', S.ENVIADO: 'Enviado', S.RESPONDIO: 'Respondió', S.REBOTADO: 'Rebotado', S.NO_INTERESADO: 'No interesado', S.DESCARTADO: 'Descartado'}
TONO = {'interesado': 'Interesado', 'neutral': 'Neutral', 'no_interesado': 'No interesado'}
_f = lambda d: d.astimezone().strftime('%Y-%m-%d %H:%M') if d else ''  # noqa: E731


def build_report(slug: str, prospects: ProspectRepo, events: EventRepo, writer: ReportWriter) -> bytes:
    """Un solo libro con las 3 hojas; `slug` decide cuál abre activa."""
    if slug not in SLUGS:
        raise LookupError('Reporte desconocido')
    ultimo: dict[tuple[int, str], object] = {}
    for e in reversed(events.recent(('sent', 'reply', 'bounce'), 100_000)):  # del más viejo al más nuevo: gana el último
        ultimo[(e.prospect_id, e.type)] = e
    ps = prospects.list()

    def base(p):
        return [f'{p.first_name} {p.last_name}'.strip(), p.company, p.title, p.email or '', p.country, p.list_name or p.source_file]

    cols = ['Nombre', 'Empresa', 'Cargo', 'Correo', 'País', 'Lista / archivo']
    resp, sin, todo = [], [], []
    for p in ps:
        s, r, b = ultimo.get((p.id, 'sent')), ultimo.get((p.id, 'reply')), ultimo.get((p.id, 'bounce'))
        if p.status in (S.RESPONDIO, S.NO_INTERESADO):
            resp.append(base(p) + [ETIQUETA[p.status], TONO.get(r.tone, 'Sin clasificar') if r else '', _f(r.occurred_at) if r else '', r.snippet if r else ''])
        elif p.status in (S.ENVIADO, S.REBOTADO):
            sin.append(base(p) + [ETIQUETA[p.status], _f(s.occurred_at) if s else '', _f(b.occurred_at) if b else ''])
        todo.append(base(p) + [ETIQUETA[p.status], p.discard_reason.replace('_', ' '), _f(s.occurred_at) if s else '',
                               _f(r.occurred_at) if r else '', TONO.get(r.tone, '') if r and r.tone else ''])
    sheets = {
        'Respondieron': (cols + ['Estado', 'Tono', 'Fecha de respuesta', 'Mensaje'], resp),
        'Sin respuesta': (cols + ['Estado', 'Enviado', 'Rebotó'], sin),
        'Completo': (cols + ['Estado', 'Motivo de descarte', 'Enviado', 'Respondió', 'Tono'], todo),
    }
    return writer.write(sheets, SLUGS[slug])
