"""Resetea el acceso de administrador (permite volver a crear la contraseña desde el navegador).
Uso: cd backend && .venv/bin/python -m app.infrastructure.reset_admin"""
import os

from dotenv import load_dotenv
from sqlmodel import Session, delete

from app.infrastructure.persistence.sqlite_repos import make_engine
from app.infrastructure.persistence.sqlite_settings import AdminRow

if __name__ == '__main__':
    load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))
    db_path = os.environ.get('DB_PATH', 'data/app.db')
    engine = make_engine(db_path)
    with Session(engine) as s:
        s.exec(delete(AdminRow))
        s.commit()
    print('Listo: abre la app en el navegador para crear una nueva contraseña de administrador.')
