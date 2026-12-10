from dataclasses import dataclass, field


@dataclass
class MailConfig:
    provider: str = 'none'  # none | outlook_graph | gmail_smtp | smtp
    smtp_user: str = ''
    smtp_password: str = ''
    smtp_host: str = 'smtp.gmail.com'
    smtp_port: int = 587
    imap_host: str = 'imap.gmail.com'
    azure_tenant_id: str = ''
    azure_client_id: str = ''
    azure_client_secret: str = ''
    msal_cache: str = ''
    microsoft_account: str = ''


@dataclass
class AppConfig:
    mode: str = 'simulado'  # simulado | prueba | real
    test_recipient: str = ''
    per_day: int = 50
    delay_seconds: float = 30.0
    sync_minutes: float = 10.0
    sender_name: str = ''
    sender_title: str = ''
    sender_phone: str = ''
    company_url: str = ''
    mail: MailConfig = field(default_factory=MailConfig)


@dataclass
class UserAccount:
    email: str
    name: str
    password_hash: str
    role: str = 'soporte'  # soporte | cliente
    session_version: int = 1
    id: int | None = None
