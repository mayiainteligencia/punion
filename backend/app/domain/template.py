from dataclasses import dataclass


@dataclass
class EmailTemplate:
    name: str
    kind: str  # primer_contacto | seguimiento
    subject: str
    body: str  # admite {nombre} {empresa} {cargo}
    id: int | None = None
