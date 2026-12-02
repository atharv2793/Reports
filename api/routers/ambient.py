from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from api.auth import require_api_key
from api.schemas import AmbientDay
from system.services import ambient_service as svc

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.get("/daily", response_model=list[AmbientDay])
def daily(
    station: str | None = None,
    pollutant: str | None = None,
    start: date | None = None,
    end: date | None = None,
):
    """Daily values per station against NAAQS 2009. Dates are IST, inclusive."""
    if pollutant and pollutant not in svc.POLLUTANTS:
        raise HTTPException(status_code=400, detail=f"pollutant must be one of {svc.POLLUTANTS}")
    return svc.daily(station, pollutant, start, end)