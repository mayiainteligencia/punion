"""Composición: único lugar que une puertos con adaptadores.
Cada usuario autorizado tiene su propio espacio aislado (BD SQLite, ajustes, credenciales de correo y logo propios)."""
import asyncio
import os
from contextlib import asynccontextmanager
from types import SimpleNamespace

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.application.ports import MailerError
from app.domain.rules import Signature
from app.domain.settings import AppConfig, MailConfig
from app.infrastructure.apollo_file.reader import PandasApolloReader
from app.infrastructure.mail.fake_mailer import FakeMailer
from app.infrastructure.mail.graph_mailer import GraphMailer
from app.infrastructure.mail.redirect_mailer import RedirectMailer
from app.infrastructure.mail.smtp_mailer import SmtpMailer
from app.infrastructure.persistence.sqlite_repos import (
    SqliteCampaignRepo, SqliteEventRepo, SqliteImportRepo, SqliteProspectRepo, SqliteTemplateRepo, make_engine,
)
from app.infrastructure.persistence.sqlite_settings import SqliteSettingsRepo, SqliteUserRepo
from app.infrastructure.reports.xlsx_writer import XlsxWriter
from app.infrastructure.security import Crypto, load_or_create_key
from app.interfaces.api.routers import auth, campaigns, dashboard, imports, prospects, reports, settings, templates, tracking
from app.interfaces.api.routers.auth import _current_user, refresh_session_if_active, require_admin


load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))  # backend/.env; no pisa variables ya definidas


class _UnconfiguredMailer:
    def _err(self):
        raise MailerError('No hay ninguna cuenta de correo conectada. Configúrala en la sección Configuración.')
    def check(self): self._err()
    def send(self, *a, **kw): self._err()
    def fetch_inbox(self, *a, **kw): self._err()


async def _sync_periodico(app: FastAPI):
    from app.application.use_cases.sync_inbox import sync_inbox
    c = app.state.c
    while True:
        await asyncio.sleep(60)
        users = c.users.list()
        uids = [u.id for u in users if u.id is not None] or [1]
        for uid in uids:
            ws = c.workspace(uid)
            cfg = ws.config()
            if cfg.mode != 'real' or cfg.sync_minutes <= 0:
                continue
            now = asyncio.get_event_loop().time()
            if now - ws.last_sync < cfg.sync_minutes * 60:
                continue
            ws.last_sync = now
            try:
                mailer = ws.get_mailer()
                await asyncio.to_thread(lambda m=mailer, w=ws: sync_inbox(mailer=m, prospects=w.prospects, events=w.events))
            except MailerError:
                pass  # sin autorizar / sin red: se reintenta en el siguiente ciclo


def _seed_config(env, dry_run: bool | None, test_recipient: str | None, per_day: int | None, delay: float | None) -> AppConfig:
    dr = env('DRY_RUN', 'true').lower() != 'false' if dry_run is None else dry_run
    tr = env('TEST_RECIPIENT', '') if test_recipient is None else test_recipient
    mode = 'simulado' if dr else 'prueba' if tr else 'real'
    smtp_user = env('SMTP_USER', '')
    smtp_host = env('SMTP_HOST', 'smtp.gmail.com')
    if smtp_user:
        provider = 'gmail_smtp' if 'gmail' in smtp_host.lower() else 'smtp'
    elif env('AZURE_CLIENT_ID', ''):
        provider = 'outlook_graph'
    else:
        provider = 'none'
    return AppConfig(
        mode=mode,
        test_recipient=tr,
        per_day=int(env('SEND_PER_DAY', '50')) if per_day is None else per_day,
        delay_seconds=float(env('SEND_DELAY_SECONDS', '30')) if delay is None else delay,
        sync_minutes=float(env('SYNC_MINUTES', '10')),
        sender_name=env('SENDER_NAME', ''),
        sender_title=env('SENDER_TITLE', ''),
        sender_phone=env('SENDER_PHONE', ''),
        company_url=env('COMPANY_URL', ''),
        mail=MailConfig(
            provider=provider,
            smtp_user=smtp_user,
            smtp_password=env('SMTP_PASSWORD', ''),
            smtp_host=smtp_host,
            smtp_port=int(env('SMTP_PORT', '587')),
            imap_host=env('IMAP_HOST', 'imap.gmail.com'),
            azure_tenant_id=env('AZURE_TENANT_ID', ''),
            azure_client_id=env('AZURE_CLIENT_ID', ''),
            azure_client_secret=env('AZURE_CLIENT_SECRET', ''),
        ),
    )


def create_app(db_path: str | None = None, *, mailer=None, dry_run: bool | None = None, test_recipient: str | None = None,
               per_day: int | None = None, delay: float | None = None, require_auth: bool | None = None) -> FastAPI:
    env = os.environ.get
    # relativa a backend/, no a la carpeta de arranque: si no, se abre una BD vacía y «desaparecen» los prospectos
    actual_db = db_path or os.path.join(os.path.dirname(__file__), '..', env('DB_PATH', 'data/app.db'))
    data_dir = os.path.dirname(os.path.abspath(actual_db)) or '.'
    key_env = env('SECRET_KEY', '').encode()
    key = key_env if key_env else load_or_create_key(os.path.join(data_dir, 'secret.key'))
    crypto = Crypto(key)

    main_engine = make_engine(actual_db)
    user_repo = SqliteUserRepo(main_engine)
    default_logo = os.path.abspath(env('LOGO_PATH', os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png')))
    auth_enabled = env('DISABLE_AUTH', '').lower() != 'true' if require_auth is None else require_auth
    reader = PandasApolloReader()
    report_writer = XlsxWriter()
    app_url = env('APP_URL', 'http://localhost:5173').rstrip('/')
    oauth_flows: dict = {}

    workspaces: dict[int, SimpleNamespace] = {}

    def get_workspace(uid: int) -> SimpleNamespace:
        if uid in workspaces:
            return workspaces[uid]
        if uid == 1:
            eng = main_engine
            custom_logo = os.path.join(data_dir, 'logo.png')
            s_repo = SqliteSettingsRepo(eng, crypto)
            if s_repo.is_empty():
                s_repo.save(_seed_config(env, dry_run, test_recipient, per_day, delay))
        else:
            ws_db = os.path.join(data_dir, f'workspace_{uid}.db')
            eng = make_engine(ws_db)
            custom_logo = os.path.join(data_dir, f'logo_{uid}.png')
            s_repo = SqliteSettingsRepo(eng, crypto)
            if s_repo.is_empty():
                s_repo.save(AppConfig())  # espacio limpio y seguro (simulado, sin credenciales ajenas)

        def effective_logo_path() -> str:
            return custom_logo if os.path.exists(custom_logo) else default_logo

        def build_signature() -> Signature:
            cfg = s_repo.get()
            return Signature(cfg.sender_name, cfg.sender_title, cfg.sender_phone, cfg.company_url, logo=os.path.exists(effective_logo_path()))

        def build_mailer(real_only: bool = False):
            cfg = s_repo.get()
            if mailer is not None:
                if not real_only and cfg.mode == 'prueba' and cfg.test_recipient:
                    return RedirectMailer(mailer, cfg.test_recipient)
                return mailer
            if not real_only and cfg.mode == 'simulado':
                return FakeMailer()
            m = cfg.mail
            logo = effective_logo_path()
            if m.provider == 'outlook_graph':
                real = GraphMailer(
                    m.azure_tenant_id, m.azure_client_id, '', logo,
                    client_secret=m.azure_client_secret,
                    cache_data=m.msal_cache,
                    on_cache_change=lambda data: s_repo.set_many({'msal_cache': data}),
                )
            elif m.provider == 'gmail_smtp':
                real = SmtpMailer(m.smtp_user, m.smtp_password, cfg.sender_name, 'smtp.gmail.com', 587, 'imap.gmail.com', logo)
            elif m.provider == 'smtp':
                real = SmtpMailer(m.smtp_user, m.smtp_password, cfg.sender_name, m.smtp_host, m.smtp_port, m.imap_host, logo)
            else:
                real = _UnconfiguredMailer()
            if not real_only and cfg.mode == 'prueba' and cfg.test_recipient:
                return RedirectMailer(real, cfg.test_recipient)
            return real

        ws = SimpleNamespace(
            user_id=uid,
            reader=reader,
            prospects=SqliteProspectRepo(eng),
            imports=SqliteImportRepo(eng),
            templates=SqliteTemplateRepo(eng),
            campaigns=SqliteCampaignRepo(eng),
            events=SqliteEventRepo(eng),
            settings=s_repo,
            config=s_repo.get,
            signature=build_signature,
            get_mailer=build_mailer,
            effective_logo_path=effective_logo_path,
            logo_path=default_logo,
            custom_logo_path=custom_logo,
            report_writer=report_writer,
            sending=set(),
            oauth_flows=oauth_flows,
            app_url=app_url,
            last_sync=0.0,
        )
        workspaces[uid] = ws
        return ws

    ws1 = get_workspace(1)

    def for_request(request: Request) -> SimpleNamespace:
        u = _current_user(request)
        return get_workspace(u.id if (u and u.id) else 1)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tarea = asyncio.create_task(_sync_periodico(app))
        yield
        tarea.cancel()

    app = FastAPI(title='Power Union · Apollo', lifespan=lifespan)
    allowed_origins = sorted({app_url, 'http://localhost:5173', 'http://127.0.0.1:5173'})
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
        allow_headers=['Content-Type', 'X-Background-Poll'],
    )

    @app.middleware('http')
    async def seguridad_y_sesion(request: Request, call_next):
        response = await call_next(request)
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'same-origin'
        refresh_session_if_active(request, response)
        return response

    app.state.c = SimpleNamespace(
        # Auth global
        users=user_repo,
        crypto=crypto,
        login_attempts={},
        require_auth=auth_enabled,
        oauth_flows=oauth_flows,
        app_url=app_url,
        workspace=get_workspace,
        for_request=for_request,
        # Atajos al espacio 1 (compatibilidad con tests existentes)
        reader=ws1.reader,
        prospects=ws1.prospects,
        imports=ws1.imports,
        templates=ws1.templates,
        campaigns=ws1.campaigns,
        events=ws1.events,
        settings=ws1.settings,
        config=ws1.config,
        signature=ws1.signature,
        get_mailer=ws1.get_mailer,
        effective_logo_path=ws1.effective_logo_path,
        logo_path=ws1.logo_path,
        custom_logo_path=ws1.custom_logo_path,
        report_writer=ws1.report_writer,
        sending=ws1.sending,
    )
    app.include_router(auth.router)
    app.include_router(settings.assets)
    app.include_router(settings.router)
    app.include_router(settings.mail_router)
    protected = [Depends(require_admin)]
    for r in (imports, prospects, templates, campaigns, tracking, reports, dashboard):
        app.include_router(r.router, dependencies=protected)
    return app


app = create_app()
