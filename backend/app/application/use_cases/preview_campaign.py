from app.application.ports import CampaignRepo, ProspectRepo, TemplateRepo
from app.domain.rules import Signature, render, render_html


def preview_campaign(campaign_id: int, limit: int, templates: TemplateRepo, prospects: ProspectRepo, campaigns: CampaignRepo, signature: Signature | None = None):
    """Correos tal como saldrían, uno por prospecto: (prospect, asunto, cuerpo, html). None si la campaña no existe."""
    c = campaigns.get(campaign_id)
    if not c:
        return None
    t = templates.get(c.template_id)
    ids = set(campaigns.prospect_ids(campaign_id))
    images = [f.cid for f in templates.files(t.id) if f.cid]
    out = []
    for p in prospects.list():
        if p.id in ids:
            out.append((p, *render(t, p), render_html(t, p, signature, images) if signature else ''))
            if len(out) >= limit:
                break
    return out
