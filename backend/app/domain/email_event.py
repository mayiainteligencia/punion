from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class EmailEvent:
    prospect_id: int
    campaign_id: int | None
    type: str  # sent | reply | bounce
    graph_message_id: str = ''
    conversation_id: str = ''
    snippet: str = ''
    tone: str | None = None  # interesado | neutral | no_interesado
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    id: int | None = None
