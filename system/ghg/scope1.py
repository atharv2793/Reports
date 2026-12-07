import pandas as pd
import yaml

SCOPE1_PATH = "config/scope1_factors.yaml"
SEP = " | "
STATIONARY = "Stationary combustion"
CATEGORY_LIST = [
    "Stationary combustion",
    "Process emissions",
    "Mobile combustion",
    "Fugitive emissions",
]


def load_fuels(path: str = SCOPE1_PATH) -> dict:
    """Return {fuel name: {unit, factor_kg_co2e_per_unit}} for stationary combustion."""
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    return cfg.get("stationary_combustion") or {}


def fuel_label(fuel: str) -> str:
    """Stored category value, e.g. 'Stationary combustion | Diesel (HSD)'."""
    return f"{STATIONARY}{SEP}{fuel}"


def fuel_tco2e(quantity: float, unit: str, cfg: dict) -> float | None:
    """tCO2e = quantity x kg CO2e per unit / 1000. None if the unit is wrong or the factor is missing."""
    if unit != cfg.get("unit"):
        return None
    factor = cfg.get("factor_kg_co2e_per_unit")
    if factor is None:
        return None
    return round(quantity * factor / 1000, 3)


def stationary_rows(data: pd.DataFrame, fuels: dict) -> pd.DataFrame:
    """Scope 1 register rows for stationary combustion, with fuel name and tCO2e added."""
    d = data[data["category"].astype(str).str.startswith(STATIONARY + SEP)].copy()
    d["fuel"] = [c.split(SEP, 1)[1] for c in d["category"]]
    d["tco2e"] = [
        fuel_tco2e(q, u, fuels.get(f, {}))
        for q, u, f in zip(d["quantity"], d["unit"], d["fuel"])
    ]
    d["tco2e"] = pd.to_numeric(d["tco2e"], errors="coerce")
    return d