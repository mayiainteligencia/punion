from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum


class CampaignStatus(StrEnum):
    BORRADOR = 'borrador'
    ENVIANDO = 'enviando'
    ENVIADA = 'enviada'


@dataclass
class Campaign:
    name: str
    template_id: int
    status: CampaignStatus = CampaignStatus.BORRADOR
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    sent_at: datetime | None = None
    id: int | None = None
