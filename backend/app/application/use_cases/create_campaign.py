from app.application.ports import CampaignRepo, ProspectRepo, TemplateRepo
from app.domain.campaign import Campaign
from app.domain.rules import is_sendable


class CampaignError(ValueError):
    pass


def create_campaign(name: str, template_id: int, list_name: str, prospect_ids: list[int],
                    templates: TemplateRepo, prospects: ProspectRepo, campaigns: CampaignRepo) -> Campaign:
    """Campaña en borrador con los prospectos ENVIABLES de una lista de Apollo o de ids explícitos."""
    if not name.strip():
        raise CampaignError('La campaña necesita un nombre')
    if not templates.get(template_id):
        raise CampaignError('La plantilla no existe')
    if not list_name and not prospect_ids:
        raise CampaignError('Elige una lista o prospectos')
    pool = prospects.list(list_name=list_name)
    if prospect_ids:
        ids = set(prospect_ids)
        pool = [p for p in prospects.list() if p.id in ids]
    ids = [p.id for p in pool if is_sendable(p) and p.id is not None]
    if not ids:
        raise CampaignError('No hay prospectos enviables en esa selección')
    return campaigns.add(Campaign(name.strip(), template_id), ids)
