import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.domain.settings import UserAccount
from app.infrastructure.security import hash_password, verify_password
from app.interfaces.api.schemas import (
    AuthorizedUsersOut, AuthStatusOut, AuthUserOut, CreateUserIn, LoginIn, PasswordChangeIn, SetupIn,
)

COOKIE = 'pu_session'
SESSION_TTL = 20 * 60  # 20 minutos de inactividad
MAX_USERS = 2
MAX_ATTEMPTS = 8
WINDOW_SEC = 300

router = APIRouter(prefix='/auth', tags=['auth'])


def _user_out(u: UserAccount) -> AuthUserOut:
    return AuthUserOut(id=u.id or 0, email=u.email, name=u.name, role=u.role)


def _current_user(request: Request) -> UserAccount | None:
    c = request.app.state.c
    if not c.require_auth:
        users = c.users.list()
        return users[0] if users else UserAccount('local@powerunion', 'Power Union', '', 'soporte', 1, 1)
    token = request.cookies.get(COOKIE, '')
    parsed = c.crypto.parse_session(token) if token else None
    if not parsed:
        return None
    uid, ver = parsed
    u = c.users.get(uid)
    if not u or u.session_version != ver:
        return None
    return u


def require_admin(request: Request) -> UserAccount:
    u = _current_user(request)
    if not u:
        raise HTTPException(401, 'Inicia sesión para continuar')
    return u


def _set_cookie(response: Response, request: Request, user: UserAccount) -> None:
    secure = request.url.scheme == 'https' or request.headers.get('x-forwarded-proto') == 'https'
    token = request.app.state.c.crypto.make_session(user.id or 0, user.session_version, SESSION_TTL)
    response.set_cookie(COOKIE, token, max_age=SESSION_TTL, httponly=True, samesite='lax', secure=secure, path='/')


def refresh_session_if_active(request: Request, response: Response) -> None:
    """Extiende la sesión 20 min en actividad real; ignora el polling automático en segundo plano."""
    if request.url.path == '/auth/logout' or request.headers.get('x-background-poll') == '1':
        return
    if not request.app.state.c.require_auth:
        return
    u = _current_user(request)
    if u:
        _set_cookie(response, request, u)


def _check_rate_limit(request: Request) -> list[float]:
    ip = request.client.host if request.client else 'local'
    now = time.time()
    attempts: dict[str, list[float]] = request.app.state.c.login_attempts
    recent = [t for t in attempts.get(ip, []) if now - t < WINDOW_SEC]
    attempts[ip] = recent
    if len(recent) >= MAX_ATTEMPTS:
        raise HTTPException(429, 'Demasiados intentos fallidos. Espera unos minutos e inténtalo de nuevo.')
    return recent


def _validate_credentials(name: str, email: str, password: str) -> tuple[str, str]:
    n, em = name.strip(), email.strip().lower()
    if not n:
        raise HTTPException(400, 'Ingresa un nombre')
    if not re.fullmatch(r'\S+@\S+\.\S+', em):
        raise HTTPException(400, 'Correo no válido')
    if len(password) < 8:
        raise HTTPException(400, 'La contraseña debe tener al menos 8 caracteres')
    return n, em


@router.get('/status', response_model=AuthStatusOut)
def estado(request: Request):
    c = request.app.state.c
    users = c.users.list()
    if not c.require_auth:
        u = _current_user(request)
        return AuthStatusOut(configured=True, authenticated=True, user=_user_out(u) if u else None)
    u = _current_user(request)
    return AuthStatusOut(
        configured=len(users) > 0,
        authenticated=u is not None,
        user=_user_out(u) if u else None,
    )


@router.post('/setup', response_model=AuthUserOut, status_code=201)
def configurar_inicial(request: Request, body: SetupIn, response: Response):
    c = request.app.state.c
    if c.users.list():
        raise HTTPException(409, 'El acceso inicial ya fue configurado')
    name, email = _validate_credentials(body.name, body.email, body.password)
    acc = c.users.add(UserAccount(email=email, name=name, password_hash=hash_password(body.password), role='soporte'))
    _set_cookie(response, request, acc)
    return _user_out(acc)


@router.post('/login', response_model=AuthUserOut)
def iniciar_sesion(request: Request, body: LoginIn, response: Response):
    c = request.app.state.c
    recent = _check_rate_limit(request)
    u = c.users.by_email(body.email)
    if not u or not verify_password(body.password, u.password_hash):
        recent.append(time.time())
        raise HTTPException(401, 'Correo o contraseña incorrectos')
    recent.clear()
    _set_cookie(response, request, u)
    return _user_out(u)


@router.post('/logout')
def cerrar_sesion(response: Response):
    response.delete_cookie(COOKIE, path='/')
    return {'ok': True}


@router.post('/password')
def cambiar_password(request: Request, body: PasswordChangeIn, response: Response, user: UserAccount = Depends(require_admin)):
    c = request.app.state.c
    if not user.id or not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, 'La contraseña actual no es correcta')
    if len(body.new_password) < 8:
        raise HTTPException(400, 'La nueva contraseña debe tener al menos 8 caracteres')
    user.password_hash = hash_password(body.new_password)
    user.session_version += 1
    saved = c.users.save(user)
    _set_cookie(response, request, saved)
    return {'ok': True}


@router.get('/users', response_model=AuthorizedUsersOut)
def listar_usuarios(request: Request, _: UserAccount = Depends(require_admin)):
    users = request.app.state.c.users.list()
    return AuthorizedUsersOut(max_users=MAX_USERS, users=[_user_out(u) for u in users])


@router.post('/users', response_model=AuthUserOut, status_code=201)
def agregar_usuario(request: Request, body: CreateUserIn, user: UserAccount = Depends(require_admin)):
    if user.role != 'soporte':
        raise HTTPException(403, 'Solo el usuario de soporte puede administrar los accesos autorizados')
    c = request.app.state.c
    actuales = c.users.list()
    if len(actuales) >= MAX_USERS:
        raise HTTPException(409, f'Límite alcanzado: solo se permiten {MAX_USERS} usuarios autorizados')
    name, email = _validate_credentials(body.name, body.email, body.password)
    if c.users.by_email(email):
        raise HTTPException(409, 'Ese correo ya está en la lista de usuarios autorizados')
    nuevo = c.users.add(UserAccount(email=email, name=name, password_hash=hash_password(body.password), role=body.role))
    return _user_out(nuevo)


@router.delete('/users/{user_id}')
def quitar_usuario(request: Request, user_id: int, user: UserAccount = Depends(require_admin)):
    if user.role != 'soporte':
        raise HTTPException(403, 'Solo el usuario de soporte puede administrar los accesos autorizados')
    if user.id == user_id:
        raise HTTPException(400, 'No puedes eliminar tu propia cuenta activa')
    if not request.app.state.c.users.delete(user_id):
        raise HTTPException(404, 'Usuario no encontrado')
    return {'deleted': 1}
