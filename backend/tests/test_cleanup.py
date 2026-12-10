from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.application.ports import InboxMessage
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.main import create_app
from datetime import datetime, timedelta, timezone

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'


@pytest.fixture
def c(tmp_path):
    fake = FakeMailer()
    cl = TestClient(create_app(str(tmp_path / 't.db'), mailer=fake, dry_run=False, test_recipient='', delay=0, per_day=100))
    cl.fake = fake
    cl.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    return cl


def campana(c, enviar=False):
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'S', 'body': 'x'}).json()
    cid = c.post('/campaigns', json={'name': 'C', 'template_id': t['id'], 'list': LISTA}).json()['id']
    if enviar: c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    return t['id'], cid


def test_plantilla_en_uso_no_se_borra_y_luego_si(c):
    tid, cid = campana(c)
    assert c.delete(f'/templates/{tid}').status_code == 409
    assert c.delete(f'/campaigns/{cid}').json() == {'deleted': 1}
    assert c.delete(f'/templates/{tid}').json() == {'deleted': 1} and c.get('/templates').json() == []
    assert c.delete(f'/templates/{tid}').status_code == 404 and c.delete(f'/campaigns/{cid}').status_code == 404


def test_borrar_campana_enviada_conserva_historial(c):
    _, cid = campana(c, enviar=True)
    assert c.delete(f'/campaigns/{cid}').status_code == 200
    assert c.get('/campaigns').json() == [] and len(c.get('/tracking/activity').json()) == 14  # los 14 envíos siguen en el historial
    assert all(p['status'] == 'enviado' for p in c.get('/prospects', params={'status': 'enviado'}).json())


def test_no_se_borra_campana_enviandose(c):
    _, cid = campana(c)
    c.app.state.c.sending.add(cid)
    assert c.delete(f'/campaigns/{cid}').status_code == 409


def test_borrar_prospecto_y_proteccion_de_baja(c):
    _, cid = campana(c, enviar=True)
    p1, p2 = sorted(c.get('/prospects', params={'status': 'enviado'}).json(), key=lambda p: p['id'])[:2]
    assert c.delete(f"/prospects/{p1['id']}").json() == {'deleted': 1}
    assert len(c.get('/tracking/activity').json()) == 13  # sus eventos se fueron con él
    c.fake.inbox = [InboxMessage('b', 'fake-conv-2', p2['email'], 'Re', 'BAJA', datetime.now(timezone.utc) + timedelta(minutes=1))]
    c.post('/tracking/sync')
    r = c.delete(f"/prospects/{p2['id']}")
    assert r.status_code == 409 and 'no volver a escribirle' in r.json()['detail']
    assert c.delete(f"/prospects/{p2['id']}", params={'force': True}).status_code == 200
    assert c.delete('/prospects/9999').status_code == 404


def test_borrar_descartados_en_bloque(c):
    assert c.delete('/prospects', params={'status': 'nuevo'}).status_code == 400  # solo descartados
    assert c.delete('/prospects', params={'status': 'descartado'}).json() == {'deleted': 11}
    assert len(c.get('/prospects').json()) == 14


def test_borrar_importacion_con_y_sin_prospectos(c):
    campana(c, enviar=True)  # 14 enviados: no se tocan
    iid = c.get('/imports').json()[0]['id']
    assert c.delete(f'/imports/{iid}', params={'with_prospects': True}).json() == {'deleted': 11}  # solo los 11 sin contactar
    assert len(c.get('/prospects').json()) == 14 and c.get('/imports').json() == []
    assert c.delete(f'/imports/{iid}').status_code == 404
