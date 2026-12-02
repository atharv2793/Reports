from pydantic import BaseModel


class Reading(BaseModel):
    ts: str
    pollutant: str
    value: float
    limit_value: float | None
    status: str


class SummaryRow(BaseModel):
    pollutant: str
    limit: float | None
    mean: float
    max: float
    intervals: int
    over_limit_intervals: int | None
    warning_intervals: int | None


class TonnesRow(BaseModel):
    fy: str
    pollutant: str
    tonnes: float


class TonnesResponse(BaseModel):
    flue_gas_flow_nm3_per_hr: float
    rows: list[TonnesRow]


class AmbientDay(BaseModel):
    station: str
    pollutant: str
    day: str
    averaging: str
    value: float
    limit: float
    unit: str
    exceeds: bool


class Scope2Row(BaseModel):
    facility: str
    month: str
    mwh: float
    factor: float | None
    tco2e: float | None


class Scope3Row(BaseModel):
    fy: str
    category: str
    unit: str
    status: str
    quantity: float
    tco2e: float | None