from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.application.ports import InboxMessage
from app.domain.rules import strip_quoted
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.main import create_app

CONSTR = Path(__file__).resolve().parents[2] / 'dataEx' / 'apollo-contacts-export 25 directores sector construcción.csv'
LISTA = 'Directores de Compras — Constructoras México'


def test_strip_quoted_outlook_gmail_y_colapsado():
    outlook = 'holaaaa\n\n________________________________\nDe: yo@gmail.com <yo@gmail.com>\nEnviado: miércoles\nPara: x'
    assert strip_quoted(outlook) == 'holaaaa'
    assert strip_quoted(' '.join(outlook.split())) == 'holaaaa'  # ya colapsado (datos viejos)
    assert strip_quoted('Gracias, platiquemos.\n\nEl mié, 25 nov 2026 a las 12:31, Martín <m@x.com> escribió:\n> hola') == 'Gracias, platiquemos.'
    assert strip_quoted('Sí\n> cita\n> más') == 'Sí'
    assert strip_quoted('Hola, De: nada importante') == 'Hola, De: nada importante'  # «De:» sin correo no es cita
    assert strip_quoted('limpio') == 'limpio'


def test_respuesta_trae_contexto(tmp_path):
    fake = FakeMailer()
    c = TestClient(create_app(str(tmp_path / 't.db'), mailer=fake, dry_run=False, test_recipient='', delay=0, per_day=100))
    c.post('/imports', files={'file': (CONSTR.name, CONSTR.read_bytes())})
    t = c.post('/templates', json={'name': 'I', 'kind': 'primer_contacto', 'subject': 'Infraestructura para {empresa}', 'body': 'x'}).json()
    cid = c.post('/campaigns', json={'name': 'Constructoras Q4', 'template_id': t['id'], 'list': LISTA}).json()['id']
    c.post(f'/campaigns/{cid}/send', json={'confirm': True})
    p1 = sorted(c.get('/prospects', params={'status': 'enviado'}).json(), key=lambda p: p['id'])[0]
    fake.inbox = [InboxMessage('r', 'fake-conv-1', p1['email'], 'Re', 'Nos interesa\n\n________\nDe: a@b.mx\nEnviado: hoy', datetime.now(timezone.utc) + timedelta(minutes=1))]
    c.post('/tracking/sync')
    r = c.get('/tracking/replies').json()[0]
    assert r['snippet'] == 'Nos interesa'
    assert r['campaign_name'] == 'Constructoras Q4' and r['source_file'] == LISTA and r['sent_subject'].startswith('Infraestructura para ')
    assert r['title'] == p1['title'] and r['sent_at']
    assert c.patch(f"/tracking/replies/{r['id']}", json={'tone': 'neutral'}).json()['campaign_name'] == 'Constructoras Q4'
