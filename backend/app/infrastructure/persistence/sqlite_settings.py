"""Persistencia en SQLite de configuración (con secretos cifrados) y cuenta única de administrador."""
from sqlmodel import Field, Session, SQLModel, select

from app.domain.settings import AppConfig, MailConfig, UserAccount
from app.infrastructure.security import Crypto

SECRET_KEYS = {'smtp_password', 'azure_client_secret', 'msal_cache'}


class SettingRow(SQLModel, table=True):
    __tablename__ = 'app_setting'
    key: str = Field(primary_key=True)
    value: str = ''


class AdminRow(SQLModel, table=True):
    __tablename__ = 'admin_account'
    id: int = Field(default=1, primary_key=True)
    email: str
    name: str
    password_hash: str
    session_version: int = 1


class UserRow(SQLModel, table=True):
    __tablename__ = 'user_account'
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    name: str
    role: str = 'soporte'  # soporte | cliente
    password_hash: str
    session_version: int = 1


class SqliteSettingsRepo:
    def __init__(self, engine, crypto: Crypto):
        self.engine = engine
        self.crypto = crypto
        SQLModel.metadata.create_all(engine)

    def is_empty(self) -> bool:
        with Session(self.engine) as s:
            return s.exec(select(SettingRow)).first() is None

    def _raw(self) -> dict[str, str]:
        with Session(self.engine) as s:
            rows = s.exec(select(SettingRow)).all()
        out: dict[str, str] = {}
        for r in rows:
            out[r.key] = self.crypto.decrypt(r.value) if r.key in SECRET_KEYS else r.value
        return out

    def get(self) -> AppConfig:
        d = self._raw()
        def _int(k: str, default: int) -> int:
            try: return int(d.get(k, default))
            except (TypeError, ValueError): return default
        def _float(k: str, default: float) -> float:
            try: return float(d.get(k, default))
            except (TypeError, ValueError): return default
        return AppConfig(
            mode=d.get('mode', 'simulado'),
            test_recipient=d.get('test_recipient', ''),
            per_day=_int('per_day', 50),
            delay_seconds=_float('delay_seconds', 30.0),
            sync_minutes=_float('sync_minutes', 10.0),
            sender_name=d.get('sender_name', ''),
            sender_title=d.get('sender_title', ''),
            sender_phone=d.get('sender_phone', ''),
            company_url=d.get('company_url', ''),
            mail=MailConfig(
                provider=d.get('mail_provider', 'none'),
                smtp_user=d.get('smtp_user', ''),
                smtp_password=d.get('smtp_password', ''),
                smtp_host=d.get('smtp_host', 'smtp.gmail.com'),
                smtp_port=_int('smtp_port', 587),
                imap_host=d.get('imap_host', 'imap.gmail.com'),
                azure_tenant_id=d.get('azure_tenant_id', ''),
                azure_client_id=d.get('azure_client_id', ''),
                azure_client_secret=d.get('azure_client_secret', ''),
                msal_cache=d.get('msal_cache', ''),
                microsoft_account=d.get('microsoft_account', ''),
            ),
        )

    def save(self, cfg: AppConfig) -> AppConfig:
        m = cfg.mail
        pairs = {
            'mode': cfg.mode,
            'test_recipient': cfg.test_recipient,
            'per_day': str(cfg.per_day),
            'delay_seconds': str(cfg.delay_seconds),
            'sync_minutes': str(cfg.sync_minutes),
            'sender_name': cfg.sender_name,
            'sender_title': cfg.sender_title,
            'sender_phone': cfg.sender_phone,
            'company_url': cfg.company_url,
            'mail_provider': m.provider,
            'smtp_user': m.smtp_user,
            'smtp_password': m.smtp_password,
            'smtp_host': m.smtp_host,
            'smtp_port': str(m.smtp_port),
            'imap_host': m.imap_host,
            'azure_tenant_id': m.azure_tenant_id,
            'azure_client_id': m.azure_client_id,
            'azure_client_secret': m.azure_client_secret,
            'msal_cache': m.msal_cache,
            'microsoft_account': m.microsoft_account,
        }
        self.set_many(pairs)
        return self.get()

    def set_many(self, pairs: dict[str, str]) -> None:
        with Session(self.engine) as s:
            for k, v in pairs.items():
                val = self.crypto.encrypt(v) if k in SECRET_KEYS else str(v)
                row = s.get(SettingRow, k)
                if row:
                    row.value = val
                else:
                    row = SettingRow(key=k, value=val)
                s.add(row)
            s.commit()


def _to_user(r: UserRow) -> UserAccount:
    return UserAccount(r.email, r.name, r.password_hash, r.role, r.session_version, r.id)


class SqliteUserRepo:
    def __init__(self, engine):
        self.engine = engine
        SQLModel.metadata.create_all(engine)
        # Migrar cuenta única anterior (admin_account) si existe y user_account está vacía
        with Session(self.engine) as s:
            if s.exec(select(UserRow)).first() is None:
                old = s.get(AdminRow, 1)
                if old:
                    s.add(UserRow(email=old.email, name=old.name, role='soporte',
                                  password_hash=old.password_hash, session_version=old.session_version))
                    s.commit()

    def list(self) -> list[UserAccount]:
        with Session(self.engine) as s:
            return [_to_user(r) for r in s.exec(select(UserRow).order_by(UserRow.id))]

    def get(self, user_id: int) -> UserAccount | None:
        with Session(self.engine) as s:
            r = s.get(UserRow, user_id)
            return _to_user(r) if r else None

    def by_email(self, email: str) -> UserAccount | None:
        with Session(self.engine) as s:
            r = s.exec(select(UserRow).where(UserRow.email == email.strip().lower())).first()
            return _to_user(r) if r else None

    def add(self, acc: UserAccount) -> UserAccount:
        with Session(self.engine) as s:
            r = UserRow(email=acc.email, name=acc.name, role=acc.role,
                        password_hash=acc.password_hash, session_version=acc.session_version)
            s.add(r)
            s.commit()
            s.refresh(r)
            return _to_user(r)

    def save(self, acc: UserAccount) -> UserAccount:
        with Session(self.engine) as s:
            r = s.get(UserRow, acc.id)
            if not r:
                raise LookupError('Usuario no encontrado')
            r.email, r.name, r.role = acc.email, acc.name, acc.role
            r.password_hash, r.session_version = acc.password_hash, acc.session_version
            s.add(r)
            s.commit()
            s.refresh(r)
            return _to_user(r)

    def delete(self, user_id: int) -> bool:
        with Session(self.engine) as s:
            r = s.get(UserRow, user_id)
            if not r: return False
            s.delete(r)
            s.commit()
            return True
