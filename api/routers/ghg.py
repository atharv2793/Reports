from fastapi import APIRouter, Depends, Query

from api.auth import require_api_key
from api.schemas import Scope2Row, Scope3Row
from system.services import ghg_service as svc

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.get("/scope2/monthly", response_model=list[Scope2Row])
def scope2_monthly(
    year: int = Query(..., ge=2000, le=2100),
    facility: str | None = None,
):
    """Purchased electricity per facility and month, with the grid factor used for that year."""
    return svc.scope2_monthly(year, facility)


@router.get("/scope3/totals", response_model=list[Scope3Row])
def scope3_totals(
    fy: str | None = None,
    category: str | None = None,
):
    """Scope 3 totals by category and status. Only approved or reported values give tCO2e."""
    return svc.scope3_totals(fy, category)


@router.get("/factors")
def factors():
    """Factors in use: grid electricity by year, and the status of each Scope 3 activity."""
    return svc.factor_status()