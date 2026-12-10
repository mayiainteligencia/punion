from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.application.ports import InboxMessage
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.main import create_app

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'


def escenario(tmp_path):
    fake = FakeMailer()
    c = TestClient(create_app(str(tmp_path / 't.db'), mailer=fake, dry_run=False, test_recipient='', delay=0, per_day=100))
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'Hola', 'body': 'x'}).json()
    ids = [p['id'] for p in c.get('/prospects', params={'status': 'nuevo'}).json()][:6]
    cid = c.post('/campaigns', json={'name': 'Piloto', 'template_id': t['id'], 'prospect_ids': ids}).json()['id']
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    ps = {p['id']: p for p in c.get('/prospects').json()}
    orden = sorted(ids)
    t0 = datetime.now(timezone.utc)
    fake.inbox = [
        InboxMessage('r1', 'fake-conv-1', ps[orden[0]]['email'], 'Re', '=HYPERLINK("http://x","clic") interesado', t0 + timedelta(minutes=1)),
        InboxMessage('r2', 'fake-conv-2', ps[orden[1]]['email'], 'Re', 'no gracias', t0 + timedelta(minutes=2)),
        InboxMessage('b1', 'fake-conv-3', 'postmaster@x.com', 'Undeliverable', '', t0 + timedelta(minutes=3)),
    ]
    c.post('/tracking/sync')
    reps = c.get('/tracking/replies').json()
    c.patch(f"/tracking/replies/{[r for r in reps if r['prospect_id'] == orden[1]][0]['id']}", json={'tone': 'no_interesado'})
    return c


def hoja(c, slug, nombre):
    r = c.get(f'/reports/{slug}.xlsx')
    assert r.status_code == 200 and 'spreadsheetml' in r.headers['content-type']
    wb = load_workbook(BytesIO(r.content))
    assert wb.sheetnames == ['Respondieron', 'Sin respuesta', 'Completo'] and wb.active.title == nombre
    return wb


def test_reporte_tres_hojas(tmp_path):
    c = escenario(tmp_path)
    wb = hoja(c, 'respondieron', 'Respondieron')
    assert wb['Respondieron'].max_row == 3                      # encabezado + 2 respuestas
    assert wb['Sin respuesta'].max_row == 1 + 4                 # 6 enviados − 2 respondieron (1 rebotó, sigue aquí) = 4
    assert wb['Completo'].max_row == 1 + 25                     # los 25 prospectos del archivo
    ws = wb['Respondieron']
    assert ws['A1'].value == 'Nombre' and {ws.cell(r, 8).value for r in (2, 3)} == {'Sin clasificar', 'No interesado'}
    msg = [ws.cell(r, 10).value for r in (2, 3)]
    assert any(m.startswith('=HYPERLINK') for m in msg)
    assert all(ws.cell(r, 10).data_type == 's' for r in (2, 3))  # inyección de fórmulas neutralizada
    assert {'Rebotado', 'Enviado'} == {wb['Sin respuesta'].cell(r, 7).value for r in range(2, 6)}
    assert hoja(c, 'completo', 'Completo') and hoja(c, 'sin-respuesta', 'Sin respuesta')
    assert c.get('/reports/otro.xlsx').status_code == 404


def test_dashboard_datos_reales(tmp_path):
    c = escenario(tmp_path)
    d = c.get('/dashboard').json()
    k = d['kpis']
    assert (k['prospects'], k['enviables'], k['enviados'], k['respondieron'], k['rebotados']) == (25, 8, 6, 2, 1)
    assert k['tasa_respuesta'] == round(100 * 2 / 6, 1) and k['tasa_rebote'] == round(100 / 6, 1)
    assert {e['estado']: e['n'] for e in d['estados']} == {'nuevo': 8, 'enviado': 3, 'respondio': 1, 'no_interesado': 1, 'rebotado': 1, 'descartado': 11}
    assert d['campanas'] == [{'name': 'Piloto', 'enviados': 6, 'respuestas': 2}]


def test_dashboard_vacio(tmp_path):
    c = TestClient(create_app(str(tmp_path / 'e.db')))
    k = c.get('/dashboard').json()['kpis']
    assert k['prospects'] == 0 and k['tasa_respuesta'] == 0
