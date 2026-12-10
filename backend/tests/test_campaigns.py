from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.domain.prospect import Prospect
from app.domain.rules import render
from app.domain.template import EmailTemplate
from app.main import create_app

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'


def test_render():
    t = EmailTemplate('t', 'primer_contacto', 'Hola {nombre} de {empresa}', 'Como {cargo}, {desconocido}')
    s, b = render(t, Prospect(first_name='Ana', company='ACME', title='CTO'))
    assert s == 'Hola Ana de ACME' and b.startswith('Como CTO, {desconocido}') and 'responde BAJA' in b


@pytest.fixture
def client(tmp_path):
    c = TestClient(create_app(str(tmp_path / 't.db')))
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    return c


def plantilla(c, **kw):
    return c.post('/templates', json={'name': 'Intro', 'kind': 'primer_contacto', 'subject': 'Hola {nombre}', 'body': 'Mucho gusto, {empresa}', **kw})


def test_plantillas_crud(client):
    t = plantilla(client).json()
    r = client.put(f"/templates/{t['id']}", json={'name': 'Intro 2', 'kind': 'seguimiento', 'subject': 's', 'body': 'b'})
    assert r.json()['name'] == 'Intro 2' and client.get('/templates').json()[0]['kind'] == 'seguimiento'
    assert client.put('/templates/999', json={'name': 'x', 'kind': 'seguimiento', 'subject': 's', 'body': 'b'}).status_code == 404
    assert plantilla(client, kind='otro').status_code == 422


def test_campana_por_lista_solo_enviables_y_preview(client):
    tid = plantilla(client).json()['id']
    r = client.post('/campaigns', json={'name': 'Constructoras', 'template_id': tid, 'list': LISTA})
    assert r.status_code == 201 and r.json()['prospects'] == 14 and r.json()['status'] == 'borrador'  # 25 filas, 14 enviables
    prev = client.get(f"/campaigns/{r.json()['id']}/preview", params={'limit': 3}).json()
    assert len(prev) == 3 and all('responde BAJA' in p['body'] and '{' not in p['subject'] for p in prev)
    assert client.get('/campaigns').json()[0]['prospects'] == 14


def test_campana_por_ids_ignora_descartados(client):
    tid = plantilla(client).json()['id']
    ps = client.get('/prospects').json()
    ids = [p['id'] for p in ps if p['status'] == 'nuevo'][:2] + [p['id'] for p in ps if p['status'] == 'descartado'][:3]
    assert client.post('/campaigns', json={'name': 'x', 'template_id': tid, 'prospect_ids': ids}).json()['prospects'] == 2


def test_campana_errores(client):
    tid = plantilla(client).json()['id']
    for body in ({'name': '', 'template_id': tid, 'list': LISTA}, {'name': 'x', 'template_id': 99, 'list': LISTA},
                 {'name': 'x', 'template_id': tid}, {'name': 'x', 'template_id': tid, 'list': 'no existe'}):
        assert client.post('/campaigns', json=body).status_code == 400
    assert client.get('/campaigns/99/preview').status_code == 404
