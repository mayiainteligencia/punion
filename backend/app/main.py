"""Composición: único lugar que une puertos con adaptadores."""
import os
from types import SimpleNamespace

import asyncio
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from app.infrastructure.apollo_file.reader import PandasApolloReader
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.infrastructure.mail.graph_mailer import GraphMailer
from app.infrastructure.mail.smtp_mailer import SmtpMailer
from app.infrastructure.mail.redirect_mailer import RedirectMailer
from app.domain.rules import Signature
from app.infrastructure.reports.xlsx_writer import XlsxWriter
from app.infrastructure.persistence.sqlite_repos import (
    SqliteCampaignRepo, SqliteEventRepo, SqliteImportRepo, SqliteProspectRepo, SqliteTemplateRepo, make_engine,
)
from app.interfaces.api.routers import campaigns, dashboard, imports, prospects, reports, settings, templates, tracking


load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))  # backend/.env; no pisa variables ya definidas


async def _sync_periodico(app: FastAPI, minutos: float):
    from app.application.ports import MailerError
    from app.application.use_cases.sync_inbox import sync_inbox
    c = app.state.c
    while True:
        await asyncio.sleep(minutos * 60)
        try: await asyncio.to_thread(lambda: sync_inbox(mailer=c.mailer, prospects=c.prospects, events=c.events))
        except MailerError: pass  # sin autorizar / sin red: se reintenta en el siguiente ciclo


def _mailer_real(env, logo_path: str):
    # SMTP_USER definido → SMTP/IMAP con contraseña de aplicación (lo más simple); si no, Microsoft Graph (Azure)
    if env('SMTP_USER', ''):
        return SmtpMailer(env('SMTP_USER', ''), env('SMTP_PASSWORD', ''), env('SENDER_NAME', ''), env('SMTP_HOST', 'smtp-mail.outlook.com'),
                          int(env('SMTP_PORT', '587')), env('IMAP_HOST', 'outlook.office365.com'), logo_path)
    return GraphMailer(env('AZURE_TENANT_ID', ''), env('AZURE_CLIENT_ID', ''), env('MSAL_CACHE', 'data/msal_cache.json'), logo_path)


def create_app(db_path: str | None = None, *, mailer=None, dry_run: bool | None = None, test_recipient: str | None = None,
               per_day: int | None = None, delay: float | None = None) -> FastAPI:
    env = os.environ.get
    dry_run = env('DRY_RUN', 'true').lower() != 'false' if dry_run is None else dry_run  # seguro por defecto
    test_recipient = env('TEST_RECIPIENT', '') if test_recipient is None else test_recipient
    # simulado: FakeMailer, nada sale · prueba: Graph real pero todo a TEST_RECIPIENT · real: a los prospectos
    logo_path = os.path.abspath(env('LOGO_PATH', os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png')))
    mode = 'simulado' if dry_run else 'prueba' if test_recipient else 'real'
    if mailer is None:
        mailer = FakeMailer() if dry_run else _mailer_real(env, logo_path)
        if mode == 'prueba':
            mailer = RedirectMailer(mailer, test_recipient)

    minutos = float(env('SYNC_MINUTES', '10'))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # solo en modo real: en simulado/prueba no hay envíos reales que sincronizar
        tarea = asyncio.create_task(_sync_periodico(app, minutos)) if mode == 'real' and minutos > 0 else None
        yield
        if tarea: tarea.cancel()

    app = FastAPI(title='Power Union · Apollo', lifespan=lifespan)
    engine = make_engine(db_path or env('DB_PATH', 'data/app.db'))
    app.state.c = SimpleNamespace(
        reader=PandasApolloReader(), prospects=SqliteProspectRepo(engine), imports=SqliteImportRepo(engine),
        templates=SqliteTemplateRepo(engine), campaigns=SqliteCampaignRepo(engine), events=SqliteEventRepo(engine),
        mailer=mailer, logo_path=logo_path, report_writer=XlsxWriter(), mode=mode, persist=mode == 'real', test_recipient=test_recipient, sending=set(), signature=Signature(env('SENDER_NAME', ''), env('SENDER_TITLE', ''), env('SENDER_PHONE', ''), env('COMPANY_URL', ''), logo=os.path.exists(logo_path)),
        per_day=int(env('SEND_PER_DAY', '50')) if per_day is None else per_day,
        delay=float(env('SEND_DELAY_SECONDS', '30')) if delay is None else delay,
    )
    app.include_router(settings.assets)
    for r in (imports, prospects, templates, campaigns, settings, tracking, reports, dashboard):
        app.include_router(r.router)
    return app


app = create_app()
