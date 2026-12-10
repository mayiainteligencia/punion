from fastapi import APIRouter, Request

from app.application.use_cases.get_dashboard import get_dashboard
from app.interfaces.api.schemas import DashboardOut

router = APIRouter(prefix='/dashboard', tags=['dashboard'])


@router.get('', response_model=DashboardOut)
def resumen(request: Request):
    c = request.app.state.c.for_request(request)
    return get_dashboard(c.prospects, c.events, c.campaigns)
