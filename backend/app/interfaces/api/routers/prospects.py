from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request

from app.application.use_cases.cleanup import delete_discarded, delete_prospect

from app.interfaces.api.schemas import ProspectOut

router = APIRouter(prefix='/prospects', tags=['prospects'])


@router.get('', response_model=list[ProspectOut])
def listar(request: Request, status: str = '', list: str = '', q: str = ''):
    return [ProspectOut(**asdict(p)) for p in request.app.state.c.for_request(request).prospects.list(status, list, q)]


@router.delete('/{id}')
def eliminar(request: Request, id: int, force: bool = False):
    try:
        delete_prospect(id, force, request.app.state.c.for_request(request).prospects)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {'deleted': 1}


@router.delete('')
def eliminar_descartados(request: Request, status: str = ''):
    """Limpieza masiva: solo se permite para los descartados (no enviables)."""
    if status != 'descartado':
        raise HTTPException(400, 'Solo se pueden borrar en bloque los prospectos con status=descartado')
    return {'deleted': delete_discarded(request.app.state.c.for_request(request).prospects)}
