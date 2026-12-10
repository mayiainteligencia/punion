import base64
from pathlib import Path

from fastapi.testclient import TestClient

from app.application.ports import InboxMessage
from app.domain.prospect import Prospect
from app.domain.rules import Signature, is_unsubscribe, render_html
from app.domain.template import EmailTemplate
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.main import create_app
from datetime import datetime, timedelta, timezone

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'
T = EmailTemplate('t', 'primer_contacto', 'Hola {nombre}', 'Hola {nombre},\n\nVimos a {empresa} y queremos platicar.\nSaludos')
SIG = Signature('Martín Cortés', 'Director Comercial', '55 1234 5678', 'https://powerunion.mx')


def test_html_firma_logo_y_baja():
    h = render_html(T, Prospect(first_name='Ana', company='ACME'), SIG)
    assert 'Hola Ana,' in h and 'cid:logo' in h and 'Martín Cortés' in h and 'responde BAJA' in h and 'powerunion.mx' in h
    assert 'cid:logo' not in render_html(T, Prospect(first_name='Ana'), Signature(logo=False))


def test_html_escapa_datos_y_url_peligrosa():
    h = render_html(T, Prospect(first_name='<script>alert(1)</script>', company='A&B'), Signature(url='javascript:alert(1)'))
    assert '<script>' not in h and '&lt;script&gt;' in h and 'A&amp;B' in h and 'javascript:' not in h


def test_is_unsubscribe():
    assert is_unsubscribe('BAJA') and is_unsubscribe('  Baja, gracias') and is_unsubscribe('"baja"')
    assert not is_unsubscribe('Nos interesa, pero no den de baja el pedido') and not is_unsubscribe('bajar costos')


def montar(tmp_path):
    fake = FakeMailer()
    c = TestClient(create_app(str(tmp_path / 't.db'), mailer=fake, dry_run=False, test_recipient='', delay=0, per_day=100))
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'Hola {nombre}', 'body': 'Hola {nombre}, de {empresa}'}).json()
    cid = c.post('/campaigns', json={'name': 'C', 'template_id': t['id'], 'list': LISTA}).json()['id']
    return c, fake, cid


def test_preview_trae_html_con_logo_servible(tmp_path):
    c, _, cid = montar(tmp_path)
    p = c.get(f'/campaigns/{cid}/preview', params={'limit': 1}).json()[0]
    assert '/api/assets/logo.png' in p['html'] and 'cid:logo' not in p['html']
    r = c.get('/assets/logo.png')
    assert r.status_code == 200 and r.headers['content-type'] == 'image/png' and r.content[:4] == b'\x89PNG'


def test_envio_real_manda_html_y_prueba_no_toca_estado(tmp_path):
    c, fake, cid = montar(tmp_path)
    assert c.post(f'/campaigns/{cid}/test-send', json={'to': 'yo@prueba.mx'}).status_code == 200
    assert fake.sent[0][0] == 'yo@prueba.mx' and fake.sent[0][1].startswith('[PRUEBA]') and 'cid:logo' in fake.html[0]
    assert {p['status'] for p in c.get('/prospects').json()} <= {'nuevo', 'descartado'}
    assert c.post(f'/campaigns/{cid}/test-send', json={'to': 'mal'}).status_code == 400
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    assert len(fake.sent) == 1 + 14 and all(h and 'responde BAJA' in h for h in fake.html)


def test_graph_envia_html_con_logo_inline(monkeypatch, tmp_path):
    from app.infrastructure.mail import graph_mailer as g
    logo = tmp_path / 'logo.png'; logo.write_bytes(b'\x89PNGdata')
    enviados = []

    class R:
        def raise_for_status(self): pass
        def json(self): return {'id': 'M', 'conversationId': 'C'}

    monkeypatch.setattr(g.GraphMailer, '_token', lambda self: 'tok')
    monkeypatch.setattr(g.requests, 'post', lambda url, **kw: (enviados.append(kw.get('json')), R())[1])
    g.GraphMailer('t', 'c', logo_path=str(logo)).send('a@b.mx', 'S', 'texto', '<img src="cid:logo">')
    j = enviados[0]
    assert j['body']['contentType'] == 'HTML' and j['attachments'][0]['isInline'] and j['attachments'][0]['contentId'] == 'logo'
    assert base64.b64decode(j['attachments'][0]['contentBytes']) == b'\x89PNGdata'
    g.GraphMailer('t', 'c').send('a@b.mx', 'S', 'texto')  # sin html: texto plano, sin adjuntos
    assert enviados[2]['body']['contentType'] == 'Text' and 'attachments' not in enviados[2]  # [1] es la llamada /send


def test_baja_en_respuesta_marca_no_interesado(tmp_path):
    c, fake, cid = montar(tmp_path)
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    p1 = sorted(c.get('/prospects', params={'status': 'enviado'}).json(), key=lambda p: p['id'])[0]
    fake.inbox = [InboxMessage('b', 'fake-conv-1', p1['email'], 'Re: Hola', 'BAJA', datetime.now(timezone.utc) + timedelta(minutes=1))]
    c.post('/tracking/sync')
    assert {p['id']: p['status'] for p in c.get('/prospects').json()}[p1['id']] == 'no_interesado'
    assert c.get('/tracking/replies').json()[0]['tone'] == 'no_interesado'


def test_url_incompleta_no_genera_enlace_vacio():
    for url in ('https://', 'http://', '', 'powerunion.mx'):
        assert '<a href' not in render_html(T, Prospect(first_name='Ana'), Signature(url=url))
    assert '<a href="https://powerunion.mx"' in render_html(T, Prospect(first_name='Ana'), Signature(url='https://powerunion.mx'))
