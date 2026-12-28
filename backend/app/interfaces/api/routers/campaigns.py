from base64 import b64encode

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from app.application.use_cases.create_campaign import CampaignError, create_campaign
from app.application.use_cases.cleanup import delete_campaign
from app.application.use_cases.preview_campaign import preview_campaign
from app.application.use_cases.send_campaign import SendError, check_sendable, send_campaign, send_test
from app.interfaces.api.schemas import CampaignIn, CampaignOut, PreviewOut, RecipientOut, SendIn, SendOut, SentItem, TestSendIn

router = APIRouter(prefix='/campaigns', tags=['campaigns'])


def _out(c, n: int) -> CampaignOut:
    return CampaignOut(id=c.id, name=c.name, template_id=c.template_id, status=c.status, created_at=c.created_at, sent_at=c.sent_at, prospects=n)


@router.post('', response_model=CampaignOut, status_code=201)
def crear(request: Request, body: CampaignIn):
    c = request.app.state.c.for_request(request)
    try:
        camp = create_campaign(body.name, body.template_id, body.list, body.prospect_ids, c.templates, c.prospects, c.campaigns)
    except CampaignError as e:
        raise HTTPException(400, str(e))
    return _out(camp, len(c.campaigns.prospect_ids(camp.id)))


@router.get('', response_model=list[CampaignOut])
def listar(request: Request):
    return [_out(c, n) for c, n in request.app.state.c.for_request(request).campaigns.list()]


@router.get('/{id}/preview', response_model=list[PreviewOut])
def vista_previa(request: Request, id: int, limit: int = 5):
    c = request.app.state.c.for_request(request)
    r = preview_campaign(id, limit, c.templates, c.prospects, c.campaigns, c.signature())
    if r is None: raise HTTPException(404, 'Campaña no encontrada')
    files = c.templates.files(c.campaigns.get(id).template_id)

    def ver(h: str) -> str:  # en la vista previa las imágenes van como data: (el iframe aislado no manda la cookie)
        for f in files:
            if f.cid:
                h = h.replace(f'cid:{f.cid}"', f'data:{f.mime};base64,{b64encode(f.data).decode()}"')
        return h.replace('cid:logo', '/api/assets/logo.png')

    pdfs = [f.filename for f in files if not f.cid]
    return [PreviewOut(prospect_id=p.id, to=p.email or '', subject=s, body=b, html=ver(h), attachments=pdfs) for p, s, b, h in r]


@router.get('/{id}/recipients', response_model=list[RecipientOut])
def destinatarios(request: Request, id: int):
    c = request.app.state.c.for_request(request)
    if not c.campaigns.get(id): raise HTTPException(404, 'Campaña no encontrada')
    ids = set(c.campaigns.pending_ids(id))
    return [RecipientOut(prospect_id=p.id, name=f'{p.first_name} {p.last_name}'.strip(), email=p.email or '', company=p.company, catch_all=p.catch_all)
            for p in c.prospects.list() if p.id in ids]


@router.post('/{id}/send', response_model=SendOut)
def enviar(request: Request, id: int, body: SendIn, tasks: BackgroundTasks):
    """Real: arranca en segundo plano (respeta límite diario y pausa). Simulado/prueba: síncrono, sin tocar estados."""
    c = request.app.state.c.for_request(request)
    cfg = c.config()
    mailer = c.get_mailer()
    persist = cfg.mode == 'real'
    try:
        check_sendable(id, body.confirm, c.campaigns, mailer)
    except SendError as e:
        raise HTTPException(400, str(e))
    kw = dict(templates=c.templates, prospects=c.prospects, campaigns=c.campaigns, events=c.events, mailer=mailer, persist=persist, signature=c.signature())
    if not persist:
        r = send_campaign(id, per_day=min(3, cfg.per_day) if cfg.mode == 'prueba' else cfg.per_day, delay=0, **kw)  # prueba: tope de 3 · simulado: respeta el límite diario real
        return SendOut(mode=cfg.mode, started=False, sent=r.sent, remaining=r.remaining, stopped=r.stopped, preview=[SentItem(to=t, subject=s) for t, s in r.preview])
    if id in c.sending:
        raise HTTPException(409, 'Esta campaña ya se está enviando')
    c.sending.add(id)

    def correr():
        try: send_campaign(id, per_day=cfg.per_day, delay=cfg.delay_seconds, **kw)
        finally: c.sending.discard(id)

    tasks.add_task(correr)
    return SendOut(mode='real', started=True, sent=0, remaining=len(c.campaigns.pending_ids(id)), stopped='', preview=[])


@router.post('/{id}/test-send')
def enviar_prueba(request: Request, id: int, body: TestSendIn):
    """Te manda a ti el primer correo de la campaña, con su diseño real. No toca estados."""
    c = request.app.state.c.for_request(request)
    cfg = c.config()
    mailer = c.get_mailer()
    try:
        asunto = send_test(id, body.to, templates=c.templates, prospects=c.prospects, campaigns=c.campaigns, mailer=mailer, signature=c.signature())
    except SendError as e:
        raise HTTPException(400, str(e))
    return {'mode': cfg.mode, 'subject': asunto, 'to': body.to.strip() if cfg.mode != 'prueba' else cfg.test_recipient}


@router.delete('/{id}')
def eliminar(request: Request, id: int):
    c = request.app.state.c.for_request(request)
    try:
        delete_campaign(id, c.campaigns, c.sending)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {'deleted': 1}
