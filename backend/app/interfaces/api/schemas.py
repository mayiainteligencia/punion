from datetime import datetime

from typing import Literal

from pydantic import BaseModel, Field


class ProspectOut(BaseModel):
    id: int
    apollo_contact_id: str | None
    email: str | None
    first_name: str
    last_name: str
    title: str
    company: str
    company_domain: str
    country: str
    city: str
    industry: str
    seniority: str
    department: str
    phone: str
    linkedin_url: str
    list_name: str
    email_status_apollo: str
    catch_all: bool
    secondary_email: str
    status: str
    discard_reason: str
    source_file: str
    imported_at: datetime


class ImportOut(BaseModel):
    id: int
    filename: str
    size: int
    rows_total: int
    rows_imported: int
    rows_skipped: int
    skipped_reasons: dict[str, int]
    imported_at: datetime


class ImportResult(BaseModel):
    file: str
    rows_total: int
    imported: int
    skipped: int
    reasons: dict[str, int]


class TemplateIn(BaseModel):
    name: str = Field(min_length=1)
    kind: Literal['primer_contacto', 'seguimiento']
    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)


class TemplateOut(TemplateIn):
    id: int


IntList = list[int]  # el campo `list` tapa al tipo dentro de la clase


class CampaignIn(BaseModel):
    name: str
    template_id: int
    list: str = ''
    prospect_ids: IntList = []


class CampaignOut(BaseModel):
    id: int
    name: str
    template_id: int
    status: str
    created_at: datetime
    sent_at: datetime | None
    prospects: int


class PreviewOut(BaseModel):
    prospect_id: int
    to: str
    subject: str
    body: str
    html: str


class SendIn(BaseModel):
    confirm: bool = False


class SentItem(BaseModel):
    to: str
    subject: str


class SendOut(BaseModel):
    mode: Literal['simulado', 'prueba', 'real']
    started: bool  # real: corre en segundo plano; simulado/prueba: ya terminó
    sent: int
    remaining: int
    stopped: str
    preview: list[SentItem]


class RecipientOut(BaseModel):
    prospect_id: int
    name: str
    email: str
    company: str
    catch_all: bool


class SettingsOut(BaseModel):
    mode: Literal['simulado', 'prueba', 'real']
    test_recipient: str
    per_day: int
    delay_seconds: float


class ActivityOut(BaseModel):
    id: int
    prospect_id: int
    name: str
    company: str
    email: str
    type: Literal['sent', 'reply', 'bounce']
    snippet: str
    tone: str | None
    campaign_id: int | None
    occurred_at: datetime
    title: str = ''
    source_file: str = ''
    campaign_name: str = ''
    sent_subject: str = ''  # asunto del correo nuestro al que contestó
    sent_at: datetime | None = None


class ToneIn(BaseModel):
    tone: Literal['interesado', 'neutral', 'no_interesado']


class SyncOut(BaseModel):
    checked: int
    replies: int
    bounces: int
    ignored: int


class DashboardOut(BaseModel):
    kpis: dict[str, float]
    estados: list[dict]
    campanas: list[dict]


class TestSendIn(BaseModel):
    to: str
