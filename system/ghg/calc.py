import yaml

FACTORS_PATH = "config/ghg_factors.yaml"


def load_factors(path: str = FACTORS_PATH) -> dict:
    """Return {year: factor or None} for grid electricity."""
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    return {int(k): v for k, v in (cfg.get("electricity_grid_tco2e_per_mwh") or {}).items()}


def to_mwh(quantity: float, unit: str) -> float | None:
    """Convert an electricity quantity to MWh. None if the unit is not an energy unit."""
    if unit == "MWh":
        return quantity
    if unit == "kWh":
        return quantity / 1000
    return None


def electricity_tco2e(quantity: float, unit: str, year: int, factors: dict) -> float | None:
    """Scope 2 = MWh x grid factor. None if the unit or the year's factor is missing."""
    mwh = to_mwh(quantity, unit)
    factor = factors.get(year)
    if mwh is None or factor is None:
        return None
    return round(mwh * factor, 2)


def financial_year(period: str) -> str:
    """'2026-03' -> 'FY 2025-26' (April to March)."""
    year, month = map(int, period.split("-"))
    start = year if month >= 4 else year - 1
    return f"FY {start}-{(start + 1) % 100:02d}"