from fastapi.testclient import TestClient

from app.infrastructure.mail.fake_mailer import FakeMailer
from app.main import create_app


def test_auth_bloquea_rutas_hasta_setup_y_login(tmp_path):
    app = create_app(str(tmp_path / 'a.db'), mailer=FakeMailer(), require_auth=True)
    c = TestClient(app)

    st = c.get('/auth/status').json()
    assert st == {'configured': False, 'authenticated': False, 'user': None}
    assert c.get('/dashboard').status_code == 401
    assert c.get('/settings').status_code == 401

    # setup inicial
    r = c.post('/auth/setup', json={'name': 'Admin', 'email': 'admin@empresa.com', 'password': 'clave-segura-123'})
    assert r.status_code == 201 and r.json()['email'] == 'admin@empresa.com'
    assert c.get('/dashboard').status_code == 200

    # no permite crear un segundo admin
    assert c.post('/auth/setup', json={'name': 'Otro', 'email': 'otro@empresa.com', 'password': 'clave-segura-123'}).status_code == 409

    # cerrar sesión bloquea de nuevo
    c.post('/auth/logout')
    assert c.get('/dashboard').status_code == 401
    assert c.get('/auth/status').json() == {'configured': True, 'authenticated': False, 'user': None}

    # login incorrecto y correcto
    assert c.post('/auth/login', json={'email': 'admin@empresa.com', 'password': 'mal'}).status_code == 401
    assert c.post('/auth/login', json={'email': 'admin@empresa.com', 'password': 'clave-segura-123'}).status_code == 200
    assert c.get('/dashboard').status_code == 200


def test_cambiar_password_invalida_sesion_anterior(tmp_path):
    app = create_app(str(tmp_path / 'a.db'), mailer=FakeMailer(), require_auth=True)
    c1 = TestClient(app)
    c2 = TestClient(app)
    c1.post('/auth/setup', json={'name': 'Admin', 'email': 'admin@empresa.com', 'password': 'password-inicial'})
    c2.post('/auth/login', json={'email': 'admin@empresa.com', 'password': 'password-inicial'})
    assert c2.get('/settings').status_code == 200

    r = c1.post('/auth/password', json={'current_password': 'password-inicial', 'new_password': 'password-nueva-2'})
    assert r.status_code == 200
    assert c1.get('/settings').status_code == 200
    assert c2.get('/settings').status_code == 401


def test_settings_se_guardan_en_bd_y_cifran_secretos(tmp_path):
    db = str(tmp_path / 's.db')
    app = create_app(db, require_auth=False)
    c = TestClient(app)

    r = c.put('/settings', json={
        'mode': 'prueba',
        'test_recipient': 'pruebas@empresa.com',
        'per_day': 25,
        'delay_seconds': 15,
        'sender_name': 'Ana López',
        'sender_title': 'Ventas',
        'mail_provider': 'gmail_smtp',
        'smtp_user': 'ventas@gmail.com',
        'smtp_password': 'mi-app-password',
    })
    assert r.status_code == 200
    data = r.json()
    assert data['mode'] == 'prueba' and data['per_day'] == 25 and data['has_smtp_password'] is True
    assert data['active_account'] == 'ventas@gmail.com'
    assert 'smtp_password' not in data

    # Al reabrir la app con la misma BD, conserva la configuración
    app2 = create_app(db, require_auth=False)
    c2 = TestClient(app2)
    d2 = c2.get('/settings').json()
    assert d2['mode'] == 'prueba' and d2['sender_name'] == 'Ana López' and d2['has_smtp_password'] is True

    # El secreto en SQLite no está en texto claro
    import sqlite3
    raw = sqlite3.connect(db).execute("SELECT value FROM app_setting WHERE key='smtp_password'").fetchone()[0]
    assert 'mi-app-password' not in raw


def test_desconectar_y_subir_logo(tmp_path):
    app = create_app(str(tmp_path / 'l.db'), require_auth=False)
    c = TestClient(app)
    c.put('/settings', json={'mail_provider': 'gmail_smtp', 'smtp_user': 'a@gmail.com', 'smtp_password': 'secret'})
    r = c.post('/mail/disconnect').json()
    assert r['mail_provider'] == 'none' and r['has_smtp_password'] is False and r['active_account'] == ''

    # Logo PNG válido vs archivo inválido
    assert c.post('/settings/logo', files={'file': ('x.txt', b'no soy png')}).status_code == 400
    png = b'\x89PNG\r\n\x1a\n' + b'\x00' * 16
    assert c.post('/settings/logo', files={'file': ('logo.png', png)}).status_code == 200
    assert c.get('/assets/logo.png').content == png
    assert c.delete('/settings/logo').status_code == 200


def test_outlook_oauth_start_y_callback(tmp_path, monkeypatch):
    from app.interfaces.api.routers import settings as sr
    monkeypatch.setattr(sr, 'start_auth_flow', lambda tenant, client, redirect, secret='': {'state': 'st123', 'auth_uri': 'https://login.microsoftonline.com/fake'})
    monkeypatch.setattr(sr, 'finish_auth_flow', lambda tenant, client, flow, params, secret='': ('ventas@empresa.com', '{"AccessToken":{}}'))

    app = create_app(str(tmp_path / 'o.db'), require_auth=False)
    c = TestClient(app)
    c.put('/settings', json={'azure_tenant_id': 'tenant-1', 'azure_client_id': 'client-1'})

    r = c.post('/mail/microsoft/start', json={'redirect_uri': 'http://localhost:5173/api/mail/microsoft/callback'})
    assert r.status_code == 200 and r.json()['auth_uri'].startswith('https://login.microsoftonline.com')

    cb = c.get('/mail/microsoft/callback?state=st123&code=abc', follow_redirects=False)
    assert cb.status_code == 307 and 'mail=ok' in cb.headers['location']

    st = c.get('/settings').json()
    assert st['mail_provider'] == 'outlook_graph' and st['microsoft_connected'] is True and st['active_account'] == 'ventas@empresa.com'


def test_sesion_inactividad_headers_y_cors(tmp_path):
    app = create_app(str(tmp_path / 'sec.db'), mailer=FakeMailer(), require_auth=True)
    c = TestClient(app)
    c.post('/auth/setup', json={'name': 'Admin', 'email': 'admin@empresa.com', 'password': 'clave-segura-123'})

    # Petición normal renueva la cookie (sliding 20 min) y trae headers de seguridad
    r1 = c.get('/dashboard')
    assert r1.status_code == 200
    assert r1.headers.get('x-frame-options') == 'DENY'
    assert r1.headers.get('x-content-type-options') == 'nosniff'
    assert 'pu_session=' in r1.headers.get('set-cookie', '')

    # Polling automático en segundo plano NO renueva la sesión
    r2 = c.get('/tracking/activity', headers={'X-Background-Poll': '1'})
    assert r2.status_code == 200
    assert 'pu_session=' not in r2.headers.get('set-cookie', '')

    # CORS rechaza orígenes desconocidos
    r3 = c.get('/auth/status', headers={'Origin': 'https://sitio-malicioso.com'})
    assert r3.headers.get('access-control-allow-origin') is None


def test_lista_cerrada_maximo_dos_usuarios(tmp_path):
    app = create_app(str(tmp_path / 'u2.db'), mailer=FakeMailer(), require_auth=True)
    soporte = TestClient(app)
    cliente = TestClient(app)

    # 1er usuario (soporte)
    r1 = soporte.post('/auth/setup', json={'name': 'Martín Cortés', 'email': 'martin@empresa.com', 'password': 'clave-soporte-1'})
    assert r1.status_code == 201 and r1.json()['role'] == 'soporte'

    # Soporte agrega al 2do usuario (cliente)
    r2 = soporte.post('/auth/users', json={'name': 'Cliente', 'email': 'ventas@cliente.com', 'password': 'clave-cliente-1', 'role': 'cliente'})
    assert r2.status_code == 201 and r2.json()['role'] == 'cliente'
    cid = r2.json()['id']

    # Un 3er usuario queda bloqueado (409)
    r3 = soporte.post('/auth/users', json={'name': 'Tercero', 'email': 'tercero@otro.com', 'password': 'clave-tercero-1', 'role': 'cliente'})
    assert r3.status_code == 409

    # El cliente puede iniciar sesión, pero no gestionar usuarios (403)
    assert cliente.post('/auth/login', json={'email': 'ventas@cliente.com', 'password': 'clave-cliente-1'}).status_code == 200
    assert cliente.get('/dashboard').status_code == 200
    assert cliente.delete(f'/auth/users/{r1.json()["id"]}').status_code == 403

    # Soporte puede quitar al 2do usuario para reemplazarlo
    assert soporte.delete(f'/auth/users/{cid}').status_code == 200
    assert cliente.get('/dashboard').status_code == 401


def test_aislamiento_total_de_datos_entre_soporte_y_cliente(tmp_path):
    app = create_app(str(tmp_path / 'iso.db'), mailer=FakeMailer(), require_auth=True)
    soporte = TestClient(app)
    cliente = TestClient(app)

    soporte.post('/auth/setup', json={'name': 'Martín', 'email': 'martin@empresa.com', 'password': 'clave-soporte-1'})
    soporte.post('/auth/users', json={'name': 'Cliente', 'email': 'ventas@cliente.com', 'password': 'clave-cliente-1', 'role': 'cliente'})
    cliente.post('/auth/login', json={'email': 'ventas@cliente.com', 'password': 'clave-cliente-1'})

    # Soporte crea plantilla y configura su correo Gmail
    soporte.post('/templates', json={'name': 'Plantilla Soporte', 'kind': 'primer_contacto', 'subject': 'S', 'body': 'B'})
    soporte.put('/settings', json={'mail_provider': 'gmail_smtp', 'smtp_user': 'martin@gmail.com', 'smtp_password': 'secret1', 'sender_name': 'Martín'})

    # Cliente NO ve nada de Soporte (espacio completamente vacío y separado)
    assert cliente.get('/templates').json() == []
    assert cliente.get('/prospects').json() == []
    c_cfg = cliente.get('/settings').json()
    assert c_cfg['mail_provider'] == 'none' and c_cfg['smtp_user'] == '' and c_cfg['sender_name'] == ''

    # Cliente crea su propia plantilla, guarda su firma y cambia su propia contraseña
    cliente.post('/templates', json={'name': 'Plantilla Cliente', 'kind': 'primer_contacto', 'subject': 'C', 'body': 'B'})
    cliente.put('/settings', json={'sender_name': 'Ventas Cliente'})
    assert cliente.post('/auth/password', json={'current_password': 'clave-cliente-1', 'new_password': 'nueva-clave-cliente'}).status_code == 200

    # Soporte NO ve la plantilla ni la firma del Cliente
    assert [t['name'] for t in soporte.get('/templates').json()] == ['Plantilla Soporte']
    assert soporte.get('/settings').json()['sender_name'] == 'Martín'
    assert [t['name'] for t in cliente.get('/templates').json()] == ['Plantilla Cliente']
    assert cliente.get('/settings').json()['sender_name'] == 'Ventas Cliente'



