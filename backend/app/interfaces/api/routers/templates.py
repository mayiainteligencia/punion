from dataclasses import asdict

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.application.use_cases.cleanup import delete_template
from app.domain.template import Attachment, EmailTemplate, sniff_mime
from app.interfaces.api.schemas import TemplateIn, TemplateOut

router = APIRouter(prefix='/templates', tags=['templates'])
# ponytail: 3 MB en total porque Microsoft Graph rechaza peticiones de más de 4 MB; para más, usar su upload session
MAX_BYTES = 3 * 1024 * 1024


def _out(repo, t: EmailTemplate) -> dict:
    return {**asdict(t), 'files': [{'id': f.id, 'filename': f.filename, 'size': len(f.data)} for f in repo.files(t.id)]}


@router.post('', response_model=TemplateOut, status_code=201)
def crear(request: Request, t: TemplateIn):
    repo = request.app.state.c.for_request(request).templates
    return _out(repo, repo.add(EmailTemplate(**t.model_dump())))


@router.get('', response_model=list[TemplateOut])
def listar(request: Request):
    repo = request.app.state.c.for_request(request).templates
    return [_out(repo, t) for t in repo.list()]


@router.put('/{id}', response_model=TemplateOut)
def actualizar(request: Request, id: int, t: TemplateIn):
    repo = request.app.state.c.for_request(request).templates
    r = repo.update(EmailTemplate(**t.model_dump(), id=id))
    if not r: raise HTTPException(404, 'Plantilla no encontrada')
    return _out(repo, r)


@router.post('/{id}/files', response_model=TemplateOut, status_code=201)
async def subir_archivo(request: Request, id: int, file: UploadFile = File(...)):
    repo = request.app.state.c.for_request(request).templates
    t = repo.get(id)
    if not t: raise HTTPException(404, 'Plantilla no encontrada')
    data = await file.read(MAX_BYTES + 1)
    mime = sniff_mime(data)
    if not mime: raise HTTPException(400, 'Solo se permiten PDF o imágenes PNG, JPG o GIF')
    if len(data) + sum(len(f.data) for f in repo.files(id)) > MAX_BYTES:
        raise HTTPException(400, 'Los archivos de una plantilla no pueden pasar de 3 MB en total')
    repo.add_file(id, Attachment(file.filename or 'archivo', mime, data))
    return _out(repo, t)


@router.delete('/{id}/files/{file_id}')
def quitar_archivo(request: Request, id: int, file_id: int):
    if not request.app.state.c.for_request(request).templates.delete_file(id, file_id):
        raise HTTPException(404, 'Archivo no encontrado')
    return {'deleted': 1}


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
