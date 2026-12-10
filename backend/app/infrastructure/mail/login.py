"""Autorización única de Outlook (device code). Uso: python -m app.infrastructure.mail.login"""
import os

from .graph_mailer import SCOPES, build_app, save_cache

if __name__ == '__main__':
    tenant, client = os.environ.get('AZURE_TENANT_ID', ''), os.environ.get('AZURE_CLIENT_ID', '')
    if not tenant or not client:
        raise SystemExit('Define AZURE_TENANT_ID y AZURE_CLIENT_ID (ver .env.example)')
    path = os.environ.get('MSAL_CACHE', 'data/msal_cache.json')
    app, cache = build_app(tenant, client, path)
    flow = app.initiate_device_flow(SCOPES)
    print(flow['message'])
    r = app.acquire_token_by_device_flow(flow)
    save_cache(cache, path)
    print('Autorizado como', r.get('id_token_claims', {}).get('preferred_username', '?') if 'access_token' in r else r)
