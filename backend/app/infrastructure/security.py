"""Clave local, cifrado de secretos guardados en la BD, hash de la contraseña y cookie de sesión firmada."""
import base64
import hashlib
import hmac
import os
import secrets
import time

from cryptography.fernet import Fernet, InvalidToken


def load_or_create_key(path: str) -> bytes:
    """Una clave por instalación, en data/secret.key (fuera de git). Si se borra, los secretos guardados dejan de poder leerse."""
    if os.path.exists(path):
        return open(path, 'rb').read().strip()
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    key = Fernet.generate_key()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(key)
    return key


class Crypto:
    def __init__(self, key: bytes):
        self._f = Fernet(key)
        self._mac = hashlib.sha256(key + b':session').digest()

    def encrypt(self, s: str) -> str:
        return self._f.encrypt(s.encode()).decode() if s else ''

    def decrypt(self, s: str) -> str:
        if not s: return ''
        try:
            return self._f.decrypt(s.encode()).decode()
        except InvalidToken:
            return ''  # clave distinta (se borró secret.key): equivale a no tener el secreto

    # ---- sesión: "<expira>.<user_id>.<versión>.<firma>" ----
    def _firma(self, msg: str) -> str:
        return base64.urlsafe_b64encode(hmac.new(self._mac, msg.encode(), hashlib.sha256).digest()).decode().rstrip('=')

    def make_session(self, user_id: int, version: int, ttl_seconds: int) -> str:
        msg = f'{int(time.time()) + ttl_seconds}.{user_id}.{version}'
        return f'{msg}.{self._firma(msg)}'

    def parse_session(self, token: str) -> tuple[int, int] | None:
        """Devuelve (user_id, version) si la firma y la expiración son válidas; si no, None."""
        try:
            exp, uid, ver, firma = token.split('.')
            ok = hmac.compare_digest(firma, self._firma(f'{exp}.{uid}.{ver}'))
            if ok and int(exp) > time.time():
                return int(uid), int(ver)
            return None
        except (ValueError, AttributeError):
            return None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f'scrypt${salt.hex()}${h.hex()}'


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split('$')
        calc = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(calc.hex(), h)
    except (ValueError, AttributeError):
        return False
