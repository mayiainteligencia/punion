from fastapi.testclient import TestClient

from app.infrastructure.mail.fake_mailer import FakeMailer
from app.infrastructure.mail.smtp_mailer import build_message
from app.main import create_app

PNG, PDF = b'\x89PNG\r\n\x1a\nxx', b'%PDF-1.4 xx'
CSV = b'First Name,Email,Email Status,Email Sent\nAna,ana@acme.mx,Verified,\nLuis,luis@acme.mx,Verified,true\n'


def test_plantilla_con_imagen_y_pdf(tmp_path):
    m = FakeMailer()
    c = TestClient(create_app(str(tmp_path / 'a.db'), mailer=m, dry_run=False, test_recipient='', delay=0, require_auth=False))
    imp = c.post('/imports', files={'file': ('l.csv', CSV)}).json()
    assert imp['imported'] == 1 and imp['reasons'] == {'ya_contactado': 1}
    t = c.post('/templates', json={'name': 'n', 'kind': 'primer_contacto', 'subject': 's', 'body': 'Hola'}).json()
    url = f"/templates/{t['id']}/files"
    assert c.post(url, files={'file': ('x.exe', b'MZ')}).status_code == 400
    assert c.post(url, files={'file': ('g.pdf', PDF + b'0' * 3 * 1024 * 1024)}).status_code == 400
    c.post(url, files={'file': ('foto.png', PNG)})
    assert len(c.post(url, files={'file': ('cat.pdf', PDF)}).json()['files']) == 2

    ids = [p['id'] for p in c.get('/prospects').json() if p['status'] == 'nuevo']
    camp = c.post('/campaigns', json={'name': 'c', 'template_id': t['id'], 'prospect_ids': ids}).json()
    prev = c.get(f"/campaigns/{camp['id']}/preview").json()[0]
    assert 'data:image/png;base64,' in prev['html'] and prev['attachments'] == ['cat.pdf']

    c.post(f"/campaigns/{camp['id']}/send", json={'confirm': True})
    assert [f.filename for f in m.files[0]] == ['foto.png', 'cat.pdf']

    msg, _ = build_message('yo@x.mx', '', 'a@b.mx', 'S', 'Hola', m.html[0], PNG, m.files[0])
    partes = {p.get_filename(): p.get_content_disposition() for p in msg.walk() if p.get_filename()}
    assert partes == {'foto.png': 'inline', 'cat.pdf': 'attachment'}

    c.delete(f"/campaigns/{camp['id']}")
    c.delete(f"/templates/{t['id']}")
    nueva = c.post('/templates', json={'name': 'n2', 'kind': 'primer_contacto', 'subject': 's', 'body': 'b'}).json()
    assert nueva['files'] == []  # SQLite puede reutilizar el id: no debe heredar archivos
