from dataclasses import asdict

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.application.use_cases.cleanup import delete_import
from app.application.use_cases.import_apollo_file import import_apollo_file
from app.interfaces.api.schemas import ImportOut, ImportResult

router = APIRouter(prefix='/imports', tags=['imports'])


@router.post('', response_model=ImportResult)
async def subir(request: Request, file: UploadFile = File(...)):
    c = request.app.state.c.for_request(request)
    try:
        r = import_apollo_file(file.filename or '', await file.read(), c.reader, c.prospects, c.imports)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, 'No se pudo leer el archivo. ¿Es una exportación de Apollo?')
    return ImportResult(file=r.filename, rows_total=r.rows_total, imported=r.rows_imported, skipped=r.rows_skipped, reasons=r.skipped_reasons)


@router.get('', response_model=list[ImportOut])
def historial(request: Request):
    return [ImportOut(**asdict(f)) for f in request.app.state.c.for_request(request).imports.list()]


@router.delete('/{id}')
def eliminar(request: Request, id: int, with_prospects: bool = False):
    """Quita la importación del historial; con with_prospects=true también borra sus prospectos aún sin contactar."""
    c = request.app.state.c.for_request(request)
    try:
        return {'deleted': delete_import(id, with_prospects, c.imports, c.prospects)}
    except LookupError as e:
        raise HTTPException(404, str(e))
