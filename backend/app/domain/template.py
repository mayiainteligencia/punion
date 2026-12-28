from dataclasses import dataclass


@dataclass
class Attachment:
    filename: str
    mime: str
    data: bytes
    id: int | None = None

    @property
    def cid(self) -> str:
        """Las imágenes van dentro del cuerpo (cid); los PDF, como adjunto."""
        return f'img{self.id}' if self.mime.startswith('image/') else ''


_TIPOS = ((b'%PDF-', 'application/pdf'), (b'\x89PNG\r\n', 'image/png'), (b'\xff\xd8\xff', 'image/jpeg'), (b'GIF8', 'image/gif'))


def sniff_mime(data: bytes) -> str:
    """Tipo según el contenido (no según la extensión); '' si no se permite."""
    return next((mime for firma, mime in _TIPOS if data.startswith(firma)), '')


@dataclass
class EmailTemplate:
    name: str
    kind: str  # primer_contacto | seguimiento
    subject: str
    body: str  # admite {nombre} {empresa} {cargo}
    id: int | None = None
