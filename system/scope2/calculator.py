import yaml

FACTORS_PATH = "config/scope2.yaml"


def load_factors(path: str = FACTORS_PATH) -> dict:
    """Return {year: factor or None}."""
    cfg = yaml.safe_load(open(path)) or {}
    return {int(k): v for k, v in (cfg.get("factors") or {}).items()}


def scope2_tco2e(mwh: float, year: int, factors: dict) -> float | None:
    """Scope 2 = electricity (MWh) x grid factor (tCO2e/MWh). None if the factor is missing."""
    factor = factors.get(year)
    if factor is None:
        return None
    return round(mwh * factor, 2)