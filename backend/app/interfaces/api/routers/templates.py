from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request

from app.application.use_cases.cleanup import delete_template
from app.domain.template import EmailTemplate
from app.interfaces.api.schemas import TemplateIn, TemplateOut

router = APIRouter(prefix='/templates', tags=['templates'])


@router.post('', response_model=TemplateOut, status_code=201)
def crear(request: Request, t: TemplateIn):
    return asdict(request.app.state.c.for_request(request).templates.add(EmailTemplate(**t.model_dump())))


@router.get('', response_model=list[TemplateOut])
def listar(request: Request):
    return [asdict(t) for t in request.app.state.c.for_request(request).templates.list()]


@router.put('/{id}', response_model=TemplateOut)
def actualizar(request: Request, id: int, t: TemplateIn):
    r = request.app.state.c.for_request(request).templates.update(EmailTemplate(**t.model_dump(), id=id))
    if not r: raise HTTPException(404, 'Plantilla no encontrada')
    return asdict(r)


@router.delete('/{id}')
def eliminar(request: Request, id: int):
    c = request.app.state.c.for_request(request)
    try:
        delete_template(id, c.templates, c.campaigns)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {'deleted': 1}
