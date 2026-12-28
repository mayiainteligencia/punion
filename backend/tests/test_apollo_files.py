"""Un test por archivo de dataEx + reimportación + API. Las cifras salen de los archivos reales."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.import_apollo_file import import_apollo_file
from app.domain.prospect import ProspectStatus
from app.domain.rules import is_sendable
from app.infrastructure.apollo_file.profiler import fix_mojibake
from app.infrastructure.apollo_file.reader import PandasApolloReader
from app.infrastructure.persistence.sqlite_repos import SqliteImportRepo, SqliteProspectRepo, make_engine
from app.main import create_app

DATA = Path(__file__).resolve().parents[2] / 'dataEx'
XLSX = DATA / 'Farmacias y laboratorios apollo-contacts.xlsx'
TELXIUS = DATA / 'apollo Telxius 25 contactos.csv'
CONSTR = DATA / 'apollo-contacts-export 25 directores sector construcción.csv'
read = lambda f: PandasApolloReader().read(f.name, f.read_bytes())  # noqa: E731


def test_mojibake():
    assert fix_mojibake('DiagnÃ³sticos') == 'Diagnósticos'
    assert fix_mojibake('Nuevo León') == 'Nuevo León'


def test_xlsx_farmacias():
    ps = read(XLSX)
    assert len(ps) == 62 and sum(map(is_sendable, ps)) == 62
    assert not any('Ã' in str(v) for p in ps for v in vars(p).values())  # sin mojibake
    assert not any(p.phone.startswith("'") for p in ps)
    assert sum(p.catch_all for p in ps) == 41


def test_csv_telxius():
    ps = read(TELXIUS)
    assert len(ps) == 25 and sum(map(is_sendable, ps)) == 24
    assert [p.discard_reason for p in ps if p.status == ProspectStatus.DESCARTADO] == ['descalificado']
    assert sum(p.catch_all for p in ps if is_sendable(p)) == 24
    assert not any(p.phone.startswith("'") for p in ps)


def test_csv_construccion():
    ps = read(CONSTR)
    assert len(ps) == 25 and sum(map(is_sendable, ps)) == 14
    razones = sorted(p.discard_reason for p in ps if p.status == ProspectStatus.DESCARTADO)
    assert razones == ['email_no_verificado'] + ['sin_email'] * 10
    assert {p.list_name for p in ps} == {'Directores de Compras — Constructoras México'}


class _Fake:  # repos en memoria
    def __init__(self): self.rows, self.files = {}, []
    def upsert_many(self, ps):
        for p in ps: self.rows[p.apollo_contact_id or p.email] = p
        return len(ps), 0
    def add(self, f): self.files.append(f); return f
    def list(self): return [*self.rows.values()]


def test_caso_de_uso_dedupe_en_archivo():
    fake = _Fake()
    class R:  # mismo archivo dos veces => segunda mitad es duplicada
        def read(self, n, d): return read(TELXIUS) + read(TELXIUS)
    f = import_apollo_file('x.csv', b'', R(), fake, fake)
    assert f.rows_total == 50 and f.rows_imported == 24 and f.rows_skipped == 26
    assert f.skipped_reasons == {'descalificado': 1, 'duplicado_en_archivo': 25}
    assert len(fake.rows) == 25


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path / 'test.db')))


def subir(client, f: Path):
    return client.post('/imports', files={'file': (f.name, f.read_bytes())})


def test_api_flujo_completo(client):
    esperado = {XLSX: (62, 62, 0), TELXIUS: (25, 24, 1), CONSTR: (25, 14, 11)}
    for f, (total, ok, skip) in esperado.items():
        r = subir(client, f).json()
        assert (r['rows_total'], r['imported'], r['skipped']) == (total, ok, skip), f.name
    assert len(client.get('/prospects').json()) == 112
    assert len(client.get('/prospects', params={'status': 'nuevo'}).json()) == 100  # 62 + 24 + 14
    assert len(client.get('/imports').json()) == 3
    # reimportar no duplica
    subir(client, TELXIUS)
    assert len(client.get('/prospects').json()) == 112
    assert len(client.get('/imports').json()) == 4


def test_api_formato_invalido(client):
    assert client.post('/imports', files={'file': ('a.txt', b'x')}).status_code == 400
