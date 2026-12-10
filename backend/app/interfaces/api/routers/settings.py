import os
import re
import time
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse

from app.application.ports import MailerError
from app.domain.settings import AppConfig
from app.infrastructure.mail.graph_mailer import finish_auth_flow, start_auth_flow
from app.interfaces.api.routers.auth import require_admin
from app.interfaces.api.schemas import MailTestIn, MicrosoftStartIn, SettingsOut, SettingsUpdateIn

router = APIRouter(prefix='/settings', tags=['settings'], dependencies=[Depends(require_admin)])
mail_router = APIRouter(prefix='/mail', tags=['mail'])
assets = APIRouter(prefix='/assets', tags=['assets'])

OAUTH_TTL = 600
MAX_LOGO_BYTES = 2 * 1024 * 1024


def _active_account(cfg: AppConfig) -> str:
    m = cfg.mail
    if m.provider == 'outlook_graph':
        return m.microsoft_account if m.msal_cache else ''
    if m.provider in ('gmail_smtp', 'smtp'):
        return m.smtp_user if (m.smtp_user and m.smtp_password) else ''
    return ''


def _to_out(c, cfg: AppConfig) -> SettingsOut:
    m = cfg.mail
    return SettingsOut(
        mode=cfg.mode,
        test_recipient=cfg.test_recipient,
        per_day=cfg.per_day,
        delay_seconds=cfg.delay_seconds,
        sync_minutes=cfg.sync_minutes,
        sender_name=cfg.sender_name,
        sender_title=cfg.sender_title,
        sender_phone=cfg.sender_phone,
        company_url=cfg.company_url,
        has_logo=os.path.exists(c.effective_logo_path()),
        mail_provider=m.provider,
        smtp_user=m.smtp_user,
        has_smtp_password=bool(m.smtp_password),
        smtp_host=m.smtp_host,
        smtp_port=m.smtp_port,
        imap_host=m.imap_host,
        azure_tenant_id=m.azure_tenant_id,
        azure_client_id=m.azure_client_id,
        has_azure_secret=bool(m.azure_client_secret),
        microsoft_connected=bool(m.msal_cache),
        microsoft_account=m.microsoft_account,
        active_account=_active_account(cfg),
    )


@router.get('', response_model=SettingsOut)
def ajustes(request: Request):
    c = request.app.state.c.for_request(request)
    return _to_out(c, c.config())


@router.put('', response_model=SettingsOut)
def actualizar_ajustes(request: Request, body: SettingsUpdateIn):
    c = request.app.state.c.for_request(request)
    cfg = c.config()
    if body.mode is not None: cfg.mode = body.mode
    if body.test_recipient is not None: cfg.test_recipient = body.test_recipient.strip()
    if body.per_day is not None:
        if body.per_day < 1: raise HTTPException(400, 'El límite diario debe ser al menos 1')
        cfg.per_day = body.per_day
    if body.delay_seconds is not None:
        if body.delay_seconds < 0: raise HTTPException(400, 'La pausa entre correos no puede ser negativa')
        cfg.delay_seconds = body.delay_seconds
    if body.sync_minutes is not None:
        if body.sync_minutes < 0: raise HTTPException(400, 'El intervalo de sincronización no puede ser negativo')
        cfg.sync_minutes = body.sync_minutes
    if body.sender_name is not None: cfg.sender_name = body.sender_name.strip()
    if body.sender_title is not None: cfg.sender_title = body.sender_title.strip()
    if body.sender_phone is not None: cfg.sender_phone = body.sender_phone.strip()
    if body.company_url is not None: cfg.company_url = body.company_url.strip()

    m = cfg.mail
    if body.mail_provider is not None: m.provider = body.mail_provider
    if body.smtp_user is not None: m.smtp_user = body.smtp_user.strip()
    if body.smtp_password: m.smtp_password = body.smtp_password.strip()
    if body.smtp_host is not None: m.smtp_host = body.smtp_host.strip()
    if body.smtp_port is not None:
        if not (1 <= body.smtp_port <= 65535): raise HTTPException(400, 'Puerto SMTP no válido')
        m.smtp_port = body.smtp_port
    if body.imap_host is not None: m.imap_host = body.imap_host.strip()
    if body.azure_tenant_id is not None: m.azure_tenant_id = body.azure_tenant_id.strip()
    if body.azure_client_id is not None: m.azure_client_id = body.azure_client_id.strip()
    if body.azure_client_secret: m.azure_client_secret = body.azure_client_secret.strip()

    if cfg.mode == 'prueba' and not re.fullmatch(r'\S+@\S+\.\S+', cfg.test_recipient):
        raise HTTPException(400, 'Indica un correo de prueba válido para activar el modo prueba')

    saved = c.settings.save(cfg)
    return _to_out(c, saved)


@router.post('/logo')
async def subir_logo(request: Request, file: UploadFile = File(...)):
    c = request.app.state.c.for_request(request)
    data = await file.read()
    if not data or len(data) > MAX_LOGO_BYTES:
        raise HTTPException(400, 'El logo debe pesar menos de 2 MB')
    if not (data.startswith(b'\x89PNG') or data.startswith(b'\xff\xd8\xff')):
        raise HTTPException(400, 'Sube una imagen PNG o JPG')
    os.makedirs(os.path.dirname(c.custom_logo_path) or '.', exist_ok=True)
    with open(c.custom_logo_path, 'wb') as f:
        f.write(data)
    return {'ok': True}


@router.delete('/logo')
def quitar_logo(request: Request):
    c = request.app.state.c.for_request(request)
    if os.path.exists(c.custom_logo_path):
        os.remove(c.custom_logo_path)
    return {'ok': True}


@mail_router.post('/test', dependencies=[Depends(require_admin)])
def probar_correo(request: Request, body: MailTestIn):
    """Prueba la conexión real de la cuenta configurada (y opcionalmente manda un correo de prueba)."""
    c = request.app.state.c.for_request(request)
    mailer = c.get_mailer(real_only=True)
    try:
        mailer.check()
        if body.to.strip():
            if not re.fullmatch(r'\S+@\S+\.\S+', body.to.strip()):
                raise HTTPException(400, 'Correo de destino no válido')
            mailer.send(
                body.to.strip(),
                '[PRUEBA] Conexión correcta · Power Union',
                'Si recibes este correo, la cuenta está conectada correctamente para enviar campañas y leer respuestas.',
            )
            return {'ok': True, 'detail': f'Conexión verificada y correo de prueba enviado a {body.to.strip()}'}
        return {'ok': True, 'detail': 'Conexión verificada correctamente'}
    except MailerError as e:
        raise HTTPException(400, str(e))


@mail_router.post('/disconnect', dependencies=[Depends(require_admin)])
def desconectar_correo(request: Request):
    c = request.app.state.c.for_request(request)
    cfg = c.config()
    cfg.mail.msal_cache = ''
    cfg.mail.microsoft_account = ''
    cfg.mail.smtp_password = ''
    cfg.mail.provider = 'none'
    saved = c.settings.save(cfg)
    return _to_out(c, saved)


@mail_router.post('/microsoft/start', dependencies=[Depends(require_admin)])
def iniciar_microsoft(request: Request, body: MicrosoftStartIn):
    c = request.app.state.c.for_request(request)
    cfg = c.config()
    redirect_uri = body.redirect_uri.strip() or f'{c.app_url.rstrip("/")}/api/mail/microsoft/callback'
    try:
        flow = start_auth_flow(cfg.mail.azure_tenant_id, cfg.mail.azure_client_id, redirect_uri, cfg.mail.azure_client_secret)
    except MailerError as e:
        raise HTTPException(400, str(e))
    # limpiar flujos viejos
    now = time.time()
    for k in [k for k, (_, ts, _) in c.oauth_flows.items() if now - ts > OAUTH_TTL]:
        c.oauth_flows.pop(k, None)
    state = flow.get('state', '')
    c.oauth_flows[state] = (flow, now, c.user_id)
    return {'auth_uri': flow['auth_uri']}


@mail_router.get('/microsoft/callback')
def callback_microsoft(request: Request):
    root = request.app.state.c
    params = dict(request.query_params)
    if params.get('error'):
        msg = params.get('error_description') or params.get('error')
        return RedirectResponse(f'/?{urlencode({"seccion": "configuracion", "mail": "error", "msg": msg[:200]})}')
    state = params.get('state', '')
    entry = root.oauth_flows.pop(state, None)
    if not entry or (time.time() - entry[1]) > OAUTH_TTL:
        return RedirectResponse(f'/?{urlencode({"seccion": "configuracion", "mail": "error", "msg": "La sesión de Microsoft expiró, inténtalo de nuevo."})}')
    flow, _, uid = entry
    c = root.workspace(uid)
    cfg = c.config()
    try:
        email, cache_data = finish_auth_flow(cfg.mail.azure_tenant_id, cfg.mail.azure_client_id, flow, params, cfg.mail.azure_client_secret)
    except MailerError as e:
        return RedirectResponse(f'/?{urlencode({"seccion": "configuracion", "mail": "error", "msg": str(e)[:200]})}')
    cfg.mail.provider = 'outlook_graph'
    cfg.mail.msal_cache = cache_data
    cfg.mail.microsoft_account = email
    c.settings.save(cfg)
    return RedirectResponse(f'/?{urlencode({"seccion": "configuracion", "mail": "ok", "account": email})}')


@assets.get('/logo.png')
def logo(request: Request):
    path = request.app.state.c.for_request(request).effective_logo_path()
    if not path or not os.path.exists(path): raise HTTPException(404, 'Sin logo')
    media = 'image/jpeg' if open(path, 'rb').read(3).startswith(b'\xff\xd8\xff') else 'image/png'
    return FileResponse(path, media_type=media)
