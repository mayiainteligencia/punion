from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.application.ports import MailerError
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.infrastructure.mail.redirect_mailer import RedirectMailer
from app.main import create_app

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'


def montar(tmp_path, **kw):
    fake = FakeMailer()
    app = create_app(str(tmp_path / 't.db'), mailer=fake, delay=0, **kw)
    c = TestClient(app)
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'Hola {nombre}', 'body': 'x'}).json()
    camp = c.post('/campaigns', json={'name': 'C', 'template_id': t['id'], 'list': LISTA}).json()
    return c, fake, camp['id'], app


def test_modo_por_defecto_es_simulado_y_no_toca_estado(tmp_path):
    c, fake, cid, _ = montar(tmp_path, dry_run=True)
    assert c.get('/settings').json()['mode'] == 'simulado'
    r = c.post(f'/campaigns/{cid}/send', json={'confirm': True}).json()
    assert r['mode'] == 'simulado' and r['sent'] == 14 and r['remaining'] == 0 and r['stopped'] == ''  # simula todo (cabe en el límite diario de 50)
    assert c.get('/campaigns').json()[0]['status'] == 'borrador'
    assert {p['status'] for p in c.get('/prospects').json()} <= {'nuevo', 'descartado'}


def test_simulado_respeta_limite_diario(tmp_path):
    c, fake, cid, _ = montar(tmp_path, dry_run=True, per_day=5)
    r = c.post(f'/campaigns/{cid}/send', json={'confirm': True}).json()
    assert r['sent'] == 5 and r['remaining'] == 9 and r['stopped'] == 'limite_diario'


def test_exige_confirmacion(tmp_path):
    c, fake, cid, _ = montar(tmp_path, dry_run=False, test_recipient='')
    assert c.post(f'/campaigns/{cid}/send', json={}).status_code == 400
    assert fake.sent == []
    assert c.post('/campaigns/99/send', json={'confirm': True}).status_code == 400


def test_envio_real_completo_registra_eventos_y_estados(tmp_path):
    c, fake, cid, _ = montar(tmp_path, dry_run=False, test_recipient='', per_day=100)
    assert len(c.get(f'/campaigns/{cid}/recipients').json()) == 14
    assert c.post(f'/campaigns/{cid}/send', json={'confirm': True}).json()['started'] is True  # TestClient corre el background task
    assert len(fake.sent) == 14 and all('responde BAJA' in b for _, _, b in fake.sent)
    camp = c.get('/campaigns').json()[0]
    assert camp['status'] == 'enviada' and camp['sent_at']
    assert sum(p['status'] == 'enviado' for p in c.get('/prospects').json()) == 14
    assert c.post(f'/campaigns/{cid}/send', json={'confirm': True}).status_code == 400  # ya enviada


def test_limite_diario_y_continuar(tmp_path):
    c, fake, cid, app = montar(tmp_path, dry_run=False, test_recipient='', per_day=5)
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    assert len(fake.sent) == 5 and c.get('/campaigns').json()[0]['status'] == 'enviando'
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})  # mismo día: sin cupo
    assert len(fake.sent) == 5
    # pasadas 24 h el cupo vuelve: se reubican los eventos en el pasado
    from sqlmodel import Session, select
    from app.infrastructure.persistence.sqlite_repos import EmailEventRow
    eng = app.state.c.events.engine
    with Session(eng) as s:
        for e in s.exec(select(EmailEventRow)): e.occurred_at = datetime.now(timezone.utc) - timedelta(hours=25); s.add(e)
        s.commit()
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    assert len(fake.sent) == 10 and sum(p['status'] == 'enviado' for p in c.get('/prospects').json()) == 10


def test_modo_prueba_redirige_y_no_marca_enviado(tmp_path):
    fake = FakeMailer()
    app = create_app(str(tmp_path / 'p.db'), mailer=RedirectMailer(fake, 'yo@prueba.mx'), delay=0, dry_run=False, test_recipient='yo@prueba.mx')
    c = TestClient(app)
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'S {nombre}', 'body': 'x'}).json()
    cid = c.post('/campaigns', json={'name': 'C', 'template_id': t['id'], 'list': LISTA}).json()['id']
    r = c.post(f'/campaigns/{cid}/send', json={'confirm': True}).json()
    assert r['mode'] == 'prueba' and r['sent'] == 3
    assert {to for to, _, _ in fake.sent} == {'yo@prueba.mx'} and all(s.startswith('[PRUEBA') for _, s, _ in fake.sent)
    assert sum(p['status'] == 'enviado' for p in c.get('/prospects').json()) == 0


def test_mailer_sin_autorizar_da_400_sin_enviar(tmp_path):
    class Roto(FakeMailer):
        def check(self): raise MailerError('Outlook no autorizado')
    app = create_app(str(tmp_path / 'r.db'), mailer=Roto(), delay=0, dry_run=False, test_recipient='')
    c = TestClient(app)
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'S', 'body': 'x'}).json()
    cid = c.post('/campaigns', json={'name': 'C', 'template_id': t['id'], 'list': LISTA}).json()['id']
    r = c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    assert r.status_code == 400 and 'no autorizado' in r.json()['detail']


def test_graph_mailer_borrador_y_envio(monkeypatch):
    from app.infrastructure.mail import graph_mailer as g
    llamadas = []

    class R:
        def __init__(self, j=None): self.j = j or {}
        def raise_for_status(self): pass
        def json(self): return self.j

    monkeypatch.setattr(g.GraphMailer, '_token', lambda self: 'tok')
    monkeypatch.setattr(g.requests, 'post', lambda url, **kw: (llamadas.append((url, kw)), R({'id': 'M1', 'conversationId': 'C1'}))[1])
    m = g.GraphMailer('t', 'c').send('a@b.mx', 'Asunto', 'Cuerpo')
    assert (m.message_id, m.conversation_id) == ('M1', 'C1')
    assert llamadas[0][0].endswith('/me/messages') and llamadas[0][1]['json']['toRecipients'][0]['emailAddress']['address'] == 'a@b.mx'
    assert llamadas[1][0].endswith('/me/messages/M1/send')
