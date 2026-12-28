import os
from dataclasses import asdict
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, func, or_
from sqlmodel import Field, Session, SQLModel, create_engine, delete, select

from app.domain.campaign import Campaign, CampaignStatus
from app.domain.email_event import EmailEvent
from app.domain.template import Attachment, EmailTemplate
from app.domain.prospect import ImportFile, Prospect, ProspectStatus

IntList = list[int]  # `list` queda tapado dentro de los repos que definen .list()


class ProspectRow(SQLModel, table=True):
    __tablename__ = 'prospect'
    id: int | None = Field(default=None, primary_key=True)
    apollo_contact_id: str | None = Field(default=None, unique=True, index=True)
    email: str | None = Field(default=None, unique=True, index=True)
    first_name: str = ''
    last_name: str = ''
    title: str = ''
    company: str = ''
    company_domain: str = ''
    country: str = ''
    city: str = ''
    industry: str = ''
    seniority: str = ''
    department: str = ''
    phone: str = ''
    linkedin_url: str = ''
    list_name: str = ''
    email_status_apollo: str = ''
    catch_all: bool = False
    secondary_email: str = ''
    status: str = 'nuevo'
    discard_reason: str = ''
    source_file: str = ''
    imported_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ImportRow(SQLModel, table=True):
    __tablename__ = 'import_file'
    id: int | None = Field(default=None, primary_key=True)
    filename: str
    size: int
    rows_total: int
    rows_imported: int
    rows_skipped: int
    skipped_reasons: dict = Field(default_factory=dict, sa_column=Column(JSON))
    imported_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TemplateRow(SQLModel, table=True):
    __tablename__ = 'template'
    id: int | None = Field(default=None, primary_key=True)
    name: str
    kind: str
    subject: str
    body: str


class TemplateFileRow(SQLModel, table=True):
    __tablename__ = 'template_file'
    id: int | None = Field(default=None, primary_key=True)
    template_id: int = Field(index=True)
    filename: str
    mime: str
    data: bytes


class CampaignRow(SQLModel, table=True):
    __tablename__ = 'campaign'
    id: int | None = Field(default=None, primary_key=True)
    name: str
    template_id: int
    status: str = 'borrador'
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sent_at: datetime | None = None


class CampaignProspectRow(SQLModel, table=True):
    __tablename__ = 'campaign_prospect'
    campaign_id: int = Field(primary_key=True)
    prospect_id: int = Field(primary_key=True)
    status_in_campaign: str = 'pendiente'


class EmailEventRow(SQLModel, table=True):
    __tablename__ = 'email_event'
    id: int | None = Field(default=None, primary_key=True)
    prospect_id: int = Field(index=True)
    campaign_id: int | None = None
    type: str = Field(index=True)
    graph_message_id: str = ''
    conversation_id: str = Field(default='', index=True)
    snippet: str = ''
    tone: str | None = None
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def make_engine(path: str):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    e = create_engine(f'sqlite:///{path}', connect_args={'check_same_thread': False})
    SQLModel.metadata.create_all(e)
    return e


def _to_domain(r: ProspectRow) -> Prospect:
    d = r.model_dump()
    d['status'] = ProspectStatus(d['status'])
    return Prospect(**d)


class SqliteProspectRepo:
    def __init__(self, engine): self.engine = engine

    def upsert_many(self, prospects: list[Prospect]) -> tuple[int, int]:
        ins = upd = 0
        with Session(self.engine) as s:
            for p in prospects:
                d = asdict(p)
                d.pop('id'); d['status'] = str(p.status)
                row = None
                if p.apollo_contact_id:
                    row = s.exec(select(ProspectRow).where(ProspectRow.apollo_contact_id == p.apollo_contact_id)).first()
                if not row and p.email:
                    row = s.exec(select(ProspectRow).where(ProspectRow.email == p.email)).first()
                if row:
                    # reimportar actualiza datos; el estado de seguimiento solo se toca si aún no hay actividad
                    if row.status not in (ProspectStatus.NUEVO, ProspectStatus.DESCARTADO):
                        d['status'] = row.status; d['discard_reason'] = ''
                    for k, v in d.items():
                        setattr(row, k, v)
                    upd += 1
                else:
                    row = ProspectRow(**d); ins += 1
                s.add(row)
            s.commit()
        return ins, upd

    def delete(self, ids: list[int]) -> int:
        if not ids: return 0
        with Session(self.engine) as s:
            s.exec(delete(EmailEventRow).where(EmailEventRow.prospect_id.in_(ids)))
            s.exec(delete(CampaignProspectRow).where(CampaignProspectRow.prospect_id.in_(ids)))
            n = s.exec(delete(ProspectRow).where(ProspectRow.id.in_(ids))).rowcount
            s.commit()
        return n

    def set_status(self, id: int, status: str) -> None:
        with Session(self.engine) as s:
            row = s.get(ProspectRow, id)
            if row: row.status = str(status); s.add(row); s.commit()

    def list(self, status: str = '', list_name: str = '', q: str = '') -> list[Prospect]:
        with Session(self.engine) as s:
            stmt = select(ProspectRow)
            if status: stmt = stmt.where(ProspectRow.status == status)
            if list_name: stmt = stmt.where(ProspectRow.list_name == list_name)
            if q:
                like = f'%{q}%'
                stmt = stmt.where(or_(*(c.ilike(like) for c in (ProspectRow.first_name, ProspectRow.last_name, ProspectRow.company, ProspectRow.email, ProspectRow.title))))
            return [_to_domain(r) for r in s.exec(stmt.order_by(ProspectRow.id))]


class SqliteImportRepo:
    def __init__(self, engine): self.engine = engine

    def add(self, f: ImportFile) -> ImportFile:
        with Session(self.engine) as s:
            d = asdict(f); d.pop('id')
            row = ImportRow(**d); s.add(row); s.commit(); s.refresh(row)
            f.id = row.id
        return f

    def get(self, id: int) -> ImportFile | None:
        with Session(self.engine) as s:
            r = s.get(ImportRow, id)
            return ImportFile(**r.model_dump()) if r else None

    def delete(self, id: int) -> None:
        with Session(self.engine) as s:
            r = s.get(ImportRow, id)
            if r: s.delete(r); s.commit()

    def list(self) -> list[ImportFile]:
        with Session(self.engine) as s:
            return [ImportFile(**r.model_dump()) for r in s.exec(select(ImportRow).order_by(ImportRow.id.desc()))]


class SqliteTemplateRepo:
    def __init__(self, engine): self.engine = engine

    def add(self, t: EmailTemplate) -> EmailTemplate:
        with Session(self.engine) as s:
            row = TemplateRow(**{k: v for k, v in asdict(t).items() if k != 'id'}); s.add(row); s.commit(); s.refresh(row)
            t.id = row.id
        return t

    def update(self, t: EmailTemplate) -> EmailTemplate | None:
        with Session(self.engine) as s:
            row = s.get(TemplateRow, t.id)
            if not row: return None
            row.name, row.kind, row.subject, row.body = t.name, t.kind, t.subject, t.body
            s.add(row); s.commit()
        return t

    def delete(self, id: int) -> bool:
        with Session(self.engine) as s:
            r = s.get(TemplateRow, id)
            if r:
                s.exec(delete(TemplateFileRow).where(TemplateFileRow.template_id == id))
                s.delete(r); s.commit()
            return r is not None

    def files(self, template_id: int) -> list[Attachment]:
        with Session(self.engine) as s:
            stmt = select(TemplateFileRow).where(TemplateFileRow.template_id == template_id).order_by(TemplateFileRow.id)
            return [Attachment(r.filename, r.mime, r.data, r.id) for r in s.exec(stmt)]

    def add_file(self, template_id: int, f: Attachment) -> Attachment:
        with Session(self.engine) as s:
            row = TemplateFileRow(template_id=template_id, filename=f.filename, mime=f.mime, data=f.data); s.add(row); s.commit(); s.refresh(row)
            f.id = row.id
        return f

    def delete_file(self, template_id: int, file_id: int) -> bool:
        with Session(self.engine) as s:
            r = s.get(TemplateFileRow, file_id)
            if not r or r.template_id != template_id: return False
            s.delete(r); s.commit()
            return True

    def get(self, id: int) -> EmailTemplate | None:
        with Session(self.engine) as s:
            r = s.get(TemplateRow, id)
            return EmailTemplate(**r.model_dump()) if r else None

    def list(self) -> list[EmailTemplate]:
        with Session(self.engine) as s:
            return [EmailTemplate(**r.model_dump()) for r in s.exec(select(TemplateRow).order_by(TemplateRow.id))]


def _campaign(r: CampaignRow) -> Campaign:
    d = r.model_dump(); d['status'] = CampaignStatus(d['status'])
    return Campaign(**d)


class SqliteCampaignRepo:
    def __init__(self, engine): self.engine = engine

    def add(self, c: Campaign, prospect_ids: list[int]) -> Campaign:
        with Session(self.engine) as s:
            row = CampaignRow(name=c.name, template_id=c.template_id, status=str(c.status), created_at=c.created_at)
            s.add(row); s.commit(); s.refresh(row)
            s.add_all(CampaignProspectRow(campaign_id=row.id, prospect_id=pid) for pid in prospect_ids); s.commit()
            c.id = row.id
        return c

    def delete(self, id: int) -> bool:
        with Session(self.engine) as s:
            r = s.get(CampaignRow, id)
            if not r: return False
            s.exec(delete(CampaignProspectRow).where(CampaignProspectRow.campaign_id == id))
            s.delete(r); s.commit()
            return True

    def pending_ids(self, campaign_id: int) -> IntList:
        with Session(self.engine) as s:
            return [r.prospect_id for r in s.exec(select(CampaignProspectRow).where(
                CampaignProspectRow.campaign_id == campaign_id, CampaignProspectRow.status_in_campaign == 'pendiente'))]

    def mark(self, campaign_id: int, prospect_id: int, status: str) -> None:
        with Session(self.engine) as s:
            r = s.get(CampaignProspectRow, (campaign_id, prospect_id))
            if r: r.status_in_campaign = status; s.add(r); s.commit()

    def set_status(self, campaign_id: int, status: CampaignStatus, sent_at: datetime | None = None) -> None:
        with Session(self.engine) as s:
            r = s.get(CampaignRow, campaign_id)
            if r:
                r.status = str(status)
                if sent_at: r.sent_at = sent_at
                s.add(r); s.commit()

    def get(self, id: int) -> Campaign | None:
        with Session(self.engine) as s:
            r = s.get(CampaignRow, id)
            return _campaign(r) if r else None

    def list(self) -> list[tuple[Campaign, int]]:
        with Session(self.engine) as s:
            return [(_campaign(r), len(s.exec(select(CampaignProspectRow).where(CampaignProspectRow.campaign_id == r.id)).all()))
                    for r in s.exec(select(CampaignRow).order_by(CampaignRow.id.desc()))]

    def prospect_ids(self, campaign_id: int) -> IntList:
        with Session(self.engine) as s:
            return [r.prospect_id for r in s.exec(select(CampaignProspectRow).where(CampaignProspectRow.campaign_id == campaign_id))]


class SqliteEventRepo:
    def __init__(self, engine): self.engine = engine

    def add(self, e: EmailEvent) -> EmailEvent:
        with Session(self.engine) as s:
            row = EmailEventRow(**{k: v for k, v in asdict(e).items() if k != 'id'}); s.add(row); s.commit(); s.refresh(row)
            e.id = row.id
        return e

    def count_sent_since(self, since: datetime) -> int:
        with Session(self.engine) as s:
            return len(s.exec(select(EmailEventRow).where(EmailEventRow.type == 'sent', EmailEventRow.occurred_at >= since)).all())

    # ---- seguimiento ----
    def has_message(self, message_id: str) -> bool:
        with Session(self.engine) as s:
            return bool(message_id) and s.exec(select(EmailEventRow).where(EmailEventRow.graph_message_id == message_id)).first() is not None

    def sent_by_conversation(self, conversation_id: str) -> EmailEvent | None:
        with Session(self.engine) as s:
            r = s.exec(select(EmailEventRow).where(EmailEventRow.type == 'sent', EmailEventRow.conversation_id == conversation_id)).first()
            return _event(r) if r else None

    def _extremo(self, types: tuple[str, ...], fn) -> datetime | None:
        with Session(self.engine) as s:
            v = s.exec(select(fn(EmailEventRow.occurred_at)).where(EmailEventRow.type.in_(types))).first()
            return v.replace(tzinfo=timezone.utc) if v and v.tzinfo is None else v

    def last_inbound_at(self) -> datetime | None: return self._extremo(('reply', 'bounce'), func.max)
    def first_sent_at(self) -> datetime | None: return self._extremo(('sent',), func.min)

    def get(self, id: int) -> EmailEvent | None:
        with Session(self.engine) as s:
            r = s.get(EmailEventRow, id)
            return _event(r) if r else None

    def set_tone(self, id: int, tone: str) -> None:
        with Session(self.engine) as s:
            r = s.get(EmailEventRow, id)
            if r: r.tone = tone; s.add(r); s.commit()

    def recent(self, types: tuple[str, ...], limit: int = 200) -> list[EmailEvent]:
        with Session(self.engine) as s:
            return [_event(r) for r in s.exec(select(EmailEventRow).where(EmailEventRow.type.in_(types)).order_by(EmailEventRow.occurred_at.desc(), EmailEventRow.id.desc()).limit(limit))]


def _event(r: EmailEventRow) -> EmailEvent:
    d = r.model_dump()
    if d['occurred_at'].tzinfo is None: d['occurred_at'] = d['occurred_at'].replace(tzinfo=timezone.utc)
    return EmailEvent(**d)
