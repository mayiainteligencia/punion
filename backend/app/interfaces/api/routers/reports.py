from fastapi import APIRouter, HTTPException, Request, Response

from app.application.use_cases.build_report import build_report

router = APIRouter(prefix='/reports', tags=['reports'])
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


@router.get('/{slug}.xlsx')
def descargar(request: Request, slug: str):
    c = request.app.state.c.for_request(request)
    try:
        data = build_report(slug, c.prospects, c.events, c.report_writer)
    except LookupError as e:
        raise HTTPException(404, str(e))
    return Response(data, media_type=XLSX, headers={'Content-Disposition': f'attachment; filename="power-union-{slug}.xlsx"'})
