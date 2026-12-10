import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.domain.settings import AdminAccount
from app.infrastructure.security import hash_password, verify_password
from app.interfaces.api.schemas import AuthStatusOut, AuthUserOut, LoginIn, PasswordChangeIn, SetupIn

COOKIE = 'pu_session'
SESSION_TTL = 7 * 24 * 3600
MAX_ATTEMPTS = 8
WINDOW_SEC = 300

router = APIRouter(prefix='/auth', tags=['auth'])


def _is_authenticated(request: Request) -> bool:
    c = request.app.state.c
    if not c.require_auth:
        return True
    admin = c.admin.get()
    if not admin:
        return False
    token = request.cookies.get(COOKIE, '')
    return c.crypto.check_session(token, admin.session_version)


def require_admin(request: Request) -> None:
    if not _is_authenticated(request):
        raise HTTPException(401, 'Inicia sesión para continuar')


def _set_cookie(response: Response, request: Request, token: str) -> None:
    secure = request.url.scheme == 'https'
    response.set_cookie(COOKIE, token, max_age=SESSION_TTL, httponly=True, samesite='lax', secure=secure, path='/')


def _check_rate_limit(request: Request) -> list[float]:
    ip = request.client.host if request.client else 'local'
    now = time.time()
    attempts: dict[str, list[float]] = request.app.state.c.login_attempts
    recent = [t for t in attempts.get(ip, []) if now - t < WINDOW_SEC]
    attempts[ip] = recent
    if len(recent) >= MAX_ATTEMPTS:
        raise HTTPException(429, 'Demasiados intentos fallidos. Espera unos minutos e inténtalo de nuevo.')
    return recent


@router.get('/status', response_model=AuthStatusOut)
def estado(request: Request):
    c = request.app.state.c
    admin = c.admin.get()
    if not c.require_auth:
        u = AuthUserOut(email=admin.email, name=admin.name) if admin else AuthUserOut(email='local@powerunion', name='Power Union')
        return AuthStatusOut(configured=True, authenticated=True, user=u)
    authed = _is_authenticated(request)
    return AuthStatusOut(
        configured=admin is not None,
        authenticated=authed,
        user=AuthUserOut(email=admin.email, name=admin.name) if (authed and admin) else None,
    )


@router.post('/setup', response_model=AuthUserOut, status_code=201)
def configurar_admin(request: Request, body: SetupIn, response: Response):
    c = request.app.state.c
    if c.admin.get() is not None:
        raise HTTPException(409, 'El acceso de administrador ya está configurado')
    email = body.email.strip().lower()
    name = body.name.strip()
    if not name:
        raise HTTPException(400, 'Ingresa tu nombre')
    if not re.fullmatch(r'\S+@\S+\.\S+', email):
        raise HTTPException(400, 'Correo no válido')
    if len(body.password) < 8:
        raise HTTPException(400, 'La contraseña debe tener al menos 8 caracteres')
    acc = c.admin.save(AdminAccount(email=email, name=name, password_hash=hash_password(body.password), session_version=1))
    _set_cookie(response, request, c.crypto.make_session(acc.session_version, SESSION_TTL))
    return AuthUserOut(email=acc.email, name=acc.name)


@router.post('/login', response_model=AuthUserOut)
def iniciar_sesion(request: Request, body: LoginIn, response: Response):
    c = request.app.state.c
    recent = _check_rate_limit(request)
    admin = c.admin.get()
    email = body.email.strip().lower()
    if not admin or admin.email != email or not verify_password(body.password, admin.password_hash):
        recent.append(time.time())
        raise HTTPException(401, 'Correo o contraseña incorrectos')
    recent.clear()
    _set_cookie(response, request, c.crypto.make_session(admin.session_version, SESSION_TTL))
    return AuthUserOut(email=admin.email, name=admin.name)


@router.post('/logout')
def cerrar_sesion(response: Response):
    response.delete_cookie(COOKIE, path='/')
    return {'ok': True}


@router.post('/password', dependencies=[Depends(require_admin)])
def cambiar_password(request: Request, body: PasswordChangeIn, response: Response):
    c = request.app.state.c
    admin = c.admin.get()
    if not admin:
        raise HTTPException(400, 'No hay cuenta de administrador configurada')
    if not verify_password(body.current_password, admin.password_hash):
        raise HTTPException(400, 'La contraseña actual no es correcta')
    if len(body.new_password) < 8:
        raise HTTPException(400, 'La nueva contraseña debe tener al menos 8 caracteres')
    admin.password_hash = hash_password(body.new_password)
    admin.session_version += 1
    c.admin.save(admin)
    _set_cookie(response, request, c.crypto.make_session(admin.session_version, SESSION_TTL))
    return {'ok': True}
