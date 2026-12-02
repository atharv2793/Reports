from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query

from api.auth import require_api_key
from api.schemas import Reading, SummaryRow, TonnesResponse
from system.services import stack_service as svc

router = APIRouter(dependencies=[Depends(require_api_key)])

Pollutant = Literal["PM", "SO2", "NOx"]


@router.get("/readings", response_model=list[Reading])
def readings(
    pollutant: Pollutant,
    start: date | None = None,
    end: date | None = None,
    limit: int = Query(1000, ge=1, le=10000),
):
    """15-minute averages for one pollutant, with limit and status. Dates are IST, inclusive."""
    return svc.readings(pollutant, start, end, limit)


@router.get("/summary", response_model=list[SummaryRow])
def summary(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
):
    """Mean, max and contravention counts per pollutant for one IST month."""
    return svc.summary(year, month)


@router.get("/tonnes", response_model=TonnesResponse)
def tonnes(
    from_month: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2025-04"]),
    to_month: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-03"]),
):
    """Tonnes by financial year. Always includes the flue gas flow used (placeholder until measured)."""
    return svc.tonnes(from_month, to_month)