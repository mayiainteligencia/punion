"""Borrados. Reglas para no perder historial ni volver a escribirle a quien pidió baja."""
from app.application.ports import CampaignRepo, ImportRepo, ProspectRepo, TemplateRepo
from app.domain.campaign import CampaignStatus
from app.domain.prospect import ProspectStatus as S

SIN_CONTACTAR = (S.NUEVO, S.DESCARTADO)


def delete_template(id: int, templates: TemplateRepo, campaigns: CampaignRepo) -> None:
    if any(c.template_id == id for c, _ in campaigns.list()):
        raise ValueError('Esta plantilla la usa una campaña: elimina primero esa campaña')
    if not templates.delete(id):
        raise LookupError('Plantilla no encontrada')


def delete_campaign(id: int, campaigns: CampaignRepo, sending: set[int]) -> None:
    c = campaigns.get(id)
    if not c:
        raise LookupError('Campaña no encontrada')
    if id in sending or c.status == CampaignStatus.ENVIANDO:
        raise ValueError('La campaña se está enviando: espera a que termine')
    campaigns.delete(id)  # los eventos enviados/respuestas se conservan como historial


def delete_prospect(id: int, force: bool, prospects: ProspectRepo) -> None:
    p = next((x for x in prospects.list() if x.id == id), None)
    if not p:
        raise LookupError('Prospecto no encontrado')
    if p.status == S.NO_INTERESADO and not force:
        # si lo borras y reimportas el Excel de Apollo, volvería como «nuevo» y se le escribiría otra vez
        raise ValueError('Pidió no recibir más correos: se conserva para no volver a escribirle')
    prospects.delete([id])


def delete_discarded(prospects: ProspectRepo) -> int:
    return prospects.delete([p.id for p in prospects.list(status=S.DESCARTADO)])


def delete_import(id: int, with_prospects: bool, imports: ImportRepo, prospects: ProspectRepo) -> int:
    """Quita el registro del historial; opcionalmente también sus prospectos que NO se han contactado. Devuelve cuántos prospectos borró."""
    f = imports.get(id)
    if not f:
        raise LookupError('Importación no encontrada')
    n = 0
    if with_prospects:
        n = prospects.delete([p.id for p in prospects.list() if p.source_file == f.filename and p.status in SIN_CONTACTAR])
    imports.delete(id)
    return n
