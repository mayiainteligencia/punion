from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum


class ProspectStatus(StrEnum):
    NUEVO = 'nuevo'
    ENVIADO = 'enviado'
    RESPONDIO = 'respondio'
    REBOTADO = 'rebotado'
    NO_INTERESADO = 'no_interesado'
    DESCARTADO = 'descartado'  # no enviable; el motivo va en discard_reason


@dataclass
class Prospect:
    email: str | None = None
    apollo_contact_id: str | None = None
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
    status: ProspectStatus = ProspectStatus.NUEVO
    discard_reason: str = ''
    source_file: str = ''
    id: int | None = None
    imported_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ImportFile:
    filename: str
    size: int
    rows_total: int
    rows_imported: int
    rows_skipped: int
    skipped_reasons: dict[str, int]
    id: int | None = None
    imported_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
