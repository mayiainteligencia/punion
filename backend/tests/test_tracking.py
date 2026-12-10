from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.application.ports import InboxMessage
from app.domain.rules import is_bounce
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.main import create_app

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'
ahora = lambda m=1: datetime.now(timezone.utc) + timedelta(minutes=m)  # noqa: E731


def enviado(tmp_path):
    fake = FakeMailer()
    c = TestClient(create_app(str(tmp_path / 't.db'), mailer=fake, dry_run=False, test_recipient='', delay=0, per_day=100))
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'Hola', 'body': 'x'}).json()
    cid = c.post('/campaigns', json={'name': 'C', 'template_id': t['id'], 'list': LISTA}).json()['id']
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    return c, fake


def test_is_bounce():
    assert is_bounce('postmaster@x.com', 'hola') and is_bounce('a@b.c', 'Undeliverable: Hola') and is_bounce('a@b.c', 'No se puede entregar')
    assert not is_bounce('ana@x.com', 'Re: Hola')


def test_sync_sin_envios_no_hace_nada(tmp_path):
    c = TestClient(create_app(str(tmp_path / 't.db'), mailer=FakeMailer(), dry_run=False, test_recipient=''))
    assert c.post('/tracking/sync').json() == {'checked': 0, 'replies': 0, 'bounces': 0, 'ignored': 0}


def test_respuesta_rebote_y_tono(tmp_path):
    c, fake = enviado(tmp_path)
    prospectos = c.get('/prospects', params={'status': 'enviado'}).json()
    # conversation ids del FakeMailer: fake-conv-N en orden de envío
    por_conv = {i + 1: p for i, p in enumerate(sorted(prospectos, key=lambda p: p['id']))}
    fake.inbox = [
        InboxMessage('in-1', 'fake-conv-1', por_conv[1]['email'], 'Re: Hola', 'Nos interesa, ¿agendamos?', ahora(1)),
        InboxMessage('in-2', 'fake-conv-2', 'postmaster@x.com', 'Undeliverable: Hola', 'no se pudo entregar', ahora(2)),
        InboxMessage('in-3', '', 'mailer-daemon@x.com', 'Delivery Status Notification', f"Para {por_conv[3]['email']} fallo permanente", ahora(3)),  # solo por dirección
        InboxMessage('in-4', 'ajena', 'otro@x.com', 'Hola', 'spam', ahora(4)),  # no asociable
        InboxMessage('in-5', '', 'postmaster@x.com', 'Undeliverable', 'sin dirección conocida', ahora(5)),  # no asociable
    ]
    assert c.post('/tracking/sync').json() == {'checked': 5, 'replies': 1, 'bounces': 2, 'ignored': 2}
    assert c.post('/tracking/sync').json()['replies'] == 0  # idempotente
    est = {p['id']: p['status'] for p in c.get('/prospects').json()}
    assert est[por_conv[1]['id']] == 'respondio' and est[por_conv[2]['id']] == 'rebotado' and est[por_conv[3]['id']] == 'rebotado'
    rs = c.get('/tracking/replies').json()
    assert len(rs) == 1 and rs[0]['snippet'].startswith('Nos interesa') and rs[0]['tone'] is None
    assert {e['type'] for e in c.get('/tracking/activity').json()} == {'sent', 'reply', 'bounce'}
    # tono manual
    r = c.patch(f"/tracking/replies/{rs[0]['id']}", json={'tone': 'no_interesado'})
    assert r.json()['tone'] == 'no_interesado'
    assert {p['id']: p['status'] for p in c.get('/prospects').json()}[por_conv[1]['id']] == 'no_interesado'
    c.patch(f"/tracking/replies/{rs[0]['id']}", json={'tone': 'interesado'})
    assert {p['id']: p['status'] for p in c.get('/prospects').json()}[por_conv[1]['id']] == 'respondio'
    assert c.patch('/tracking/replies/9999', json={'tone': 'neutral'}).status_code == 404
    assert c.patch(f"/tracking/replies/{rs[0]['id']}", json={'tone': 'raro'}).status_code == 422


def test_graph_fetch_inbox_pagina(monkeypatch):
    from app.infrastructure.mail import graph_mailer as g
    pag = [{'value': [{'id': 'A', 'conversationId': 'C', 'from': {'emailAddress': {'address': 'x@y.mx'}}, 'subject': 'Re', 'body': {'content': 'hola'}, 'receivedDateTime': '2026-01-02T03:04:05Z'}],
            '@odata.nextLink': 'https://graph/next'},
           {'value': [{'id': 'B', 'subject': None, 'receivedDateTime': '2026-01-02T03:05:00Z'}]}]
    vistos = []

    class R:
        def __init__(self, j): self.j = j
        def raise_for_status(self): pass
        def json(self): return self.j

    monkeypatch.setattr(g.GraphMailer, '_token', lambda self: 'tok')
    monkeypatch.setattr(g.requests, 'get', lambda url, **kw: (vistos.append((url, kw.get('params'))), R(pag[len(vistos) - 1]))[1])
    ms = g.GraphMailer('t', 'c').fetch_inbox(datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert [m.message_id for m in ms] == ['A', 'B'] and ms[0].from_address == 'x@y.mx' and ms[1].subject == ''
    assert '2026-01-01T00:00:00Z' in vistos[0][1]['$filter'] and vistos[1] == ('https://graph/next', None)
