"""Microsoft Graph, flujo delegado (MSAL). Funciona con conexión web (OAuth) o con `python -m app.infrastructure.mail.login`."""
import base64
import os
from datetime import datetime, timezone
from typing import Callable

import msal
import requests

from app.application.ports import InboxMessage, MailerError, SentMessage
from app.domain.template import Attachment

SCOPES = ['Mail.Send', 'Mail.ReadWrite']  # offline_access / openid los añade MSAL solo
GRAPH = 'https://graph.microsoft.com/v1.0'


def _msal_app(tenant: str, client: str, cache: msal.SerializableTokenCache, client_secret: str = ''):
    authority = f'https://login.microsoftonline.com/{tenant or "common"}'
    if client_secret:
        return msal.ConfidentialClientApplication(client, authority=authority, client_credential=client_secret, token_cache=cache)
    return msal.PublicClientApplication(client, authority=authority, token_cache=cache)


def build_app(tenant: str, client: str, cache_path: str, client_secret: str = ''):
    cache = msal.SerializableTokenCache()
    if cache_path and os.path.exists(cache_path):
        cache.deserialize(open(cache_path).read())
    return _msal_app(tenant, client, cache, client_secret), cache


def save_cache(cache, path: str) -> None:
    if cache.has_state_changed and path:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        open(path, 'w').write(cache.serialize())


def start_auth_flow(tenant: str, client: str, redirect_uri: str, client_secret: str = '') -> dict:
    if not client.strip():
        raise MailerError('Falta el Client ID de Microsoft Entra ID (Azure).')
    cache = msal.SerializableTokenCache()
    app = _msal_app(tenant.strip() or 'common', client.strip(), cache, client_secret.strip())
    flow = app.initiate_auth_code_flow(SCOPES, redirect_uri=redirect_uri)
    if 'auth_uri' not in flow:
        raise MailerError(flow.get('error_description') or 'No se pudo iniciar el acceso con Microsoft')
    return flow


def finish_auth_flow(tenant: str, client: str, flow: dict, params: dict[str, str], client_secret: str = '') -> tuple[str, str]:
    cache = msal.SerializableTokenCache()
    app = _msal_app(tenant.strip() or 'common', client.strip(), cache, client_secret.strip())
    r = app.acquire_token_by_auth_code_flow(flow, params)
    if not r or 'access_token' not in r:
        err = (r or {}).get('error_description') or (r or {}).get('error') or 'Microsoft no devolvió un token de acceso'
        raise MailerError(err)
    claims = r.get('id_token_claims') or {}
    email = claims.get('preferred_username') or claims.get('upn') or claims.get('email') or ''
    if not email:
        accs = app.get_accounts()
        email = accs[0].get('username', '') if accs else ''
    return email, cache.serialize()


class GraphMailer:
    def __init__(self, tenant: str, client: str, cache_path: str = 'data/msal_cache.json', logo_path: str = '',
                 *, client_secret: str = '', cache_data: str | None = None, on_cache_change: Callable[[str], None] | None = None):
        self.tenant, self.client, self.client_secret = tenant, client, client_secret
        self.cache_path, self.logo_path = cache_path, logo_path
        self.cache_data, self.on_cache_change = cache_data, on_cache_change

    def _token(self) -> str:
        if not self.client:
            raise MailerError('Falta configurar el Client ID de Outlook en Configuración.')
        if self.on_cache_change is not None:
            cache = msal.SerializableTokenCache()
            if self.cache_data:
                cache.deserialize(self.cache_data)
            app = _msal_app(self.tenant or 'common', self.client, cache, self.client_secret)
            accounts = app.get_accounts()
            r = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
            if cache.has_state_changed:
                self.cache_data = cache.serialize()
                self.on_cache_change(self.cache_data)
        else:
            if not self.tenant:
                raise MailerError('Falta AZURE_TENANT_ID / AZURE_CLIENT_ID en .env')
            app, cache = build_app(self.tenant, self.client, self.cache_path, self.client_secret)
            accounts = app.get_accounts()
            r = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
            save_cache(cache, self.cache_path)
        if not r or 'access_token' not in r:
            raise MailerError('Outlook no está conectado o la sesión expiró. Conéctalo en Configuración.')
        return r['access_token']

    def check(self) -> None:
        self._token()

    def _logo(self) -> dict | None:
        if not (self.logo_path and os.path.exists(self.logo_path)): return None
        return {'@odata.type': '#microsoft.graph.fileAttachment', 'name': 'logo.png', 'contentType': 'image/png', 'isInline': True,
                'contentId': 'logo', 'contentBytes': base64.b64encode(open(self.logo_path, 'rb').read()).decode()}

    def send(self, to: str, subject: str, body: str, html: str | None = None, files: list[Attachment] = []) -> SentMessage:
        h = {'Authorization': f'Bearer {self._token()}'}
        try:
            # borrador primero: así conservamos id y conversationId para detectar respuestas
            msg_json = {'subject': subject, 'toRecipients': [{'emailAddress': {'address': to}}],
                        'body': {'contentType': 'HTML', 'content': html} if html else {'contentType': 'Text', 'content': body}}
            if html and 'cid:logo' in html and (logo := self._logo()):
                msg_json['attachments'] = [logo]  # logo incrustado: se ve sin pedir «mostrar imágenes»
            for f in files:
                inline = bool(html and f.cid and f'cid:{f.cid}' in html)
                msg_json.setdefault('attachments', []).append({
                    '@odata.type': '#microsoft.graph.fileAttachment', 'name': f.filename, 'contentType': f.mime, 'isInline': inline,
                    'contentBytes': base64.b64encode(f.data).decode(), **({'contentId': f.cid} if inline else {})})
            d = requests.post(f'{GRAPH}/me/messages', headers=h, timeout=30, json=msg_json)
            d.raise_for_status()
            msg = d.json()
            requests.post(f"{GRAPH}/me/messages/{msg['id']}/send", headers=h, timeout=30).raise_for_status()
        except requests.RequestException as e:
            raise MailerError(f'Graph rechazó el envío: {e}')
        return SentMessage(msg['id'], msg.get('conversationId', ''))

    def fetch_inbox(self, since: datetime) -> list[InboxMessage]:
        h = {'Authorization': f'Bearer {self._token()}', 'Prefer': 'outlook.body-content-type="text"'}
        url = f'{GRAPH}/me/mailFolders/inbox/messages'
        params = {'$filter': f"receivedDateTime ge {since.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
                  '$orderby': 'receivedDateTime asc', '$top': 50,
                  '$select': 'id,conversationId,from,subject,body,receivedDateTime'}
        out: list[InboxMessage] = []
        try:
            while url:
                r = requests.get(url, headers=h, params=params, timeout=30)
                r.raise_for_status()
                j = r.json()
                for m in j.get('value', []):
                    out.append(InboxMessage(
                        m['id'], m.get('conversationId', ''), (m.get('from') or {}).get('emailAddress', {}).get('address', ''),
                        m.get('subject') or '', (m.get('body') or {}).get('content', ''),
                        datetime.fromisoformat(m['receivedDateTime'].replace('Z', '+00:00'))))
                url, params = j.get('@odata.nextLink'), None  # nextLink ya trae los parámetros
        except requests.RequestException as e:
            raise MailerError(f'No se pudo leer el buzón: {e}')
        return out
