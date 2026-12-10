"""Microsoft Graph, flujo delegado (MSAL). Primero autoriza una vez: python -m app.infrastructure.mail.login"""
import base64
import os
from datetime import datetime, timezone

import msal
import requests

from app.application.ports import InboxMessage, MailerError, SentMessage

SCOPES = ['Mail.Send', 'Mail.ReadWrite']  # offline_access lo añade MSAL solo
GRAPH = 'https://graph.microsoft.com/v1.0'


def build_app(tenant: str, client: str, cache_path: str):
    cache = msal.SerializableTokenCache()
    if os.path.exists(cache_path):
        cache.deserialize(open(cache_path).read())
    return msal.PublicClientApplication(client, authority=f'https://login.microsoftonline.com/{tenant}', token_cache=cache), cache


def save_cache(cache, path: str) -> None:
    if cache.has_state_changed:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        open(path, 'w').write(cache.serialize())


class GraphMailer:
    def __init__(self, tenant: str, client: str, cache_path: str = 'data/msal_cache.json', logo_path: str = ''):
        self.tenant, self.client, self.cache_path, self.logo_path = tenant, client, cache_path, logo_path

    def _token(self) -> str:
        if not self.tenant or not self.client:
            raise MailerError('Falta AZURE_TENANT_ID / AZURE_CLIENT_ID en .env')
        app, cache = build_app(self.tenant, self.client, self.cache_path)
        accounts = app.get_accounts()
        r = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
        save_cache(cache, self.cache_path)
        if not r or 'access_token' not in r:
            raise MailerError('Outlook no autorizado: ejecuta  python -m app.infrastructure.mail.login')
        return r['access_token']

    def check(self) -> None:
        self._token()

    def _logo(self) -> dict | None:
        if not (self.logo_path and os.path.exists(self.logo_path)): return None
        return {'@odata.type': '#microsoft.graph.fileAttachment', 'name': 'logo.png', 'contentType': 'image/png', 'isInline': True,
                'contentId': 'logo', 'contentBytes': base64.b64encode(open(self.logo_path, 'rb').read()).decode()}

    def send(self, to: str, subject: str, body: str, html: str | None = None) -> SentMessage:
        h = {'Authorization': f'Bearer {self._token()}'}
        try:
            # borrador primero: así conservamos id y conversationId para detectar respuestas
            msg_json = {'subject': subject, 'toRecipients': [{'emailAddress': {'address': to}}],
                        'body': {'contentType': 'HTML', 'content': html} if html else {'contentType': 'Text', 'content': body}}
            if html and 'cid:logo' in html and (logo := self._logo()):
                msg_json['attachments'] = [logo]  # logo incrustado: se ve sin pedir «mostrar imágenes»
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
