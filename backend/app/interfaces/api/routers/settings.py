from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.interfaces.api.schemas import SettingsOut

router = APIRouter(prefix='/settings', tags=['settings'])


@router.get('', response_model=SettingsOut)
def ajustes(request: Request):
    c = request.app.state.c
    return SettingsOut(mode=c.mode, test_recipient=c.test_recipient, per_day=c.per_day, delay_seconds=c.delay)


assets = APIRouter(prefix='/assets', tags=['assets'])


@assets.get('/logo.png')
def logo(request: Request):
    path = request.app.state.c.logo_path
    if not path or not __import__('os').path.exists(path): raise HTTPException(404, 'Sin logo')
    return FileResponse(path, media_type='image/png')
