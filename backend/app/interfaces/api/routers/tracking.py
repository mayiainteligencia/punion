from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request

from app.application.ports import MailerError
from app.application.use_cases.mark_reply_tone import list_activity, mark_reply_tone
from app.application.use_cases.sync_inbox import sync_inbox
from app.interfaces.api.schemas import ActivityOut, SyncOut, ToneIn

router = APIRouter(prefix='/tracking', tags=['tracking'])


def _out(d: dict) -> ActivityOut:
    e, p = d['event'], d['prospect']
    return ActivityOut(id=e.id, prospect_id=p.id, name=f'{p.first_name} {p.last_name}'.strip(), company=p.company, email=p.email or '',
                       type=e.type, snippet=d['snippet'], tone=e.tone, campaign_id=e.campaign_id, occurred_at=e.occurred_at, title=p.title,
                       source_file=p.list_name or p.source_file, campaign_name=d['campaign_name'], sent_subject=d['sent_subject'], sent_at=d['sent_at'])


@router.post('/sync', response_model=SyncOut)
def sincronizar(request: Request):
    c = request.app.state.c.for_request(request)
    mailer = c.get_mailer()
    try:
        mailer.check()
        return asdict(sync_inbox(mailer=mailer, prospects=c.prospects, events=c.events))
    except MailerError as e:
        raise HTTPException(400, str(e))


@router.get('/replies', response_model=list[ActivityOut])
def respuestas(request: Request):
    c = request.app.state.c.for_request(request)
    return [_out(d) for d in list_activity(c.events, c.prospects, c.campaigns, ('reply',))]


@router.get('/activity', response_model=list[ActivityOut])
def actividad(request: Request):
    c = request.app.state.c.for_request(request)
    return [_out(d) for d in list_activity(c.events, c.prospects, c.campaigns, ('sent', 'reply', 'bounce'))]


@router.patch('/replies/{id}', response_model=ActivityOut)
def tono(request: Request, id: int, body: ToneIn):
    c = request.app.state.c.for_request(request)
    try:
        mark_reply_tone(id, body.tone, c.events, c.prospects)
    except LookupError as e:
        raise HTTPException(404, str(e))
    return _out(next(d for d in list_activity(c.events, c.prospects, c.campaigns, ('reply',)) if d['event'].id == id))
