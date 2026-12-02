
# import yaml

# FACTORS_PATH = "config/ghg_factors.yaml"

# # Units accepted per category, and the conversion to the factor's base unit
# BASE_UNIT = {
#     "Purchased steam": "t",
#     "Purchased heating": "GJ",
# }
# CONVERSIONS = {
#     "Purchased steam": {"t": 1.0},
#     "Purchased heating": {"GJ": 1.0, "kWh": 0.0036, "MWh": 3.6},
# }
# FACTOR_TABLE = {
#     "Purchased steam": "steam",
#     "Purchased heating": "heating",
# }


# def load_table(key: str, path: str = FACTORS_PATH) -> dict:
#     """Return {year: factor} for one table in ghg_factors.yaml, or {} if the table is missing."""
#     cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
#     return {int(k): v for k, v in (cfg.get(key) or {}).items()}


# def load_factors(path: str = FACTORS_PATH) -> dict:
#     """Return {year: factor} for grid electricity."""
#     return load_table("electricity_grid_tco2e_per_mwh", path)


# def to_mwh(quantity: float, unit: str) -> float | None:
#     """Convert an electricity quantity to MWh. None if the unit is not an electricity unit."""
#     if unit == "MWh":
#         return quantity
#     if unit == "kWh":
#         return quantity / 1000
#     return None


# def to_base(category: str, quantity: float, unit: str) -> float | None:
#     """Convert a quantity to the base unit of its category (t for steam, GJ for heating).
#     None if the category has no conversion or the unit is not accepted for it."""
#     factor = CONVERSIONS.get(category, {}).get(unit)
#     if factor is None:
#         return None
#     return quantity * factor


# def electricity_tco2e(quantity: float, unit: str, year: int, factors: dict) -> float | None:
#     """Scope 2 electricity = MWh x grid factor. None if the unit or the year's factor is missing."""
#     mwh = to_mwh(quantity, unit)
#     factor = factors.get(year)
#     if mwh is None or factor is None:
#         return None
#     return round(mwh * factor, 2)


# def scope2_tables() -> dict:
#     """All Scope 2 factor tables, loaded once per call."""
#     return {
#         "electricity": load_factors(),
#         "steam": load_table("steam_tco2e_per_t"),
#         "heating": load_table("heating_tco2e_per_gj"),
#     }


# def purchased_tco2e(category: str, quantity: float, unit: str, year: int, tables: dict) -> float | None:
#     """Scope 2 emissions for one register row, chosen by category.
#     None if the unit is not accepted, or the year's factor is missing."""
#     if category == "Electricity purchased":
#         return electricity_tco2e(quantity, unit, year, tables["electricity"])
#     table_key = FACTOR_TABLE.get(category)
#     if table_key is None:
#         return None
#     base = to_base(category, quantity, unit)
#     factor = tables[table_key].get(year)
#     if base is None or factor is None:
#         return None
#     return round(base * factor, 2)


# def financial_year(period: str) -> str:
#     """'2026-03' -> 'FY 2025-26' (April to March)."""
#     year, month = map(int, period.split("-"))
#     start = year if month >= 4 else year - 1
#     return f"FY {start}-{(start + 1) % 100:02d}"


import yaml

FACTORS_PATH = "config/ghg_factors.yaml"

# Base unit of each Scope 2 heat or cooling category
BASE_UNIT = {
    "Purchased steam": "t",
    "Purchased heating": "GJ",
    "Purchased cooling": "GJ",
}

# Units accepted per category, and the conversion to the base unit
CONVERSIONS = {
    "Purchased steam": {"t": 1.0},
    "Purchased heating": {"GJ": 1.0, "kWh": 0.0036, "MWh": 3.6},
    "Purchased cooling": {"GJ": 1.0, "kWh": 0.0036, "MWh": 3.6, "TRh": 0.01266},
}

FACTOR_TABLE = {
    "Purchased steam": "steam",
    "Purchased heating": "heating",
    "Purchased cooling": "cooling",
}


def load_table(key: str, path: str = FACTORS_PATH) -> dict:
    """Return {year: factor} for one table in ghg_factors.yaml, or {} if the table is missing."""
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    return {int(k): v for k, v in (cfg.get(key) or {}).items()}


def load_factors(path: str = FACTORS_PATH) -> dict:
    """Return {year: factor} for grid electricity."""
    return load_table("electricity_grid_tco2e_per_mwh", path)


def to_mwh(quantity: float, unit: str) -> float | None:
    """Convert an electricity quantity to MWh. None if the unit is not an electricity unit."""
    if unit == "MWh":
        return quantity
    if unit == "kWh":
        return quantity / 1000
    return None


def to_base(category: str, quantity: float, unit: str) -> float | None:
    """Convert a quantity to the base unit of its category (t for steam, GJ for heating and cooling).
    None if the category has no conversion or the unit is not accepted for it."""
    factor = CONVERSIONS.get(category, {}).get(unit)
    if factor is None:
        return None
    return quantity * factor


def electricity_tco2e(quantity: float, unit: str, year: int, factors: dict) -> float | None:
    """Scope 2 electricity = MWh x grid factor. None if the unit or the year's factor is missing."""
    mwh = to_mwh(quantity, unit)
    factor = factors.get(year)
    if mwh is None or factor is None:
        return None
    return round(mwh * factor, 2)


def scope2_tables() -> dict:
    """All Scope 2 factor tables, loaded once per call."""
    return {
        "electricity": load_factors(),
        "steam": load_table("steam_tco2e_per_t"),
        "heating": load_table("heating_tco2e_per_gj"),
        "cooling": load_table("cooling_tco2e_per_gj"),
    }


def purchased_tco2e(category: str, quantity: float, unit: str, year: int, tables: dict) -> float | None:
    """Scope 2 emissions for one register row, chosen by category.
    None if the unit is not accepted, or the year's factor is missing."""
    if category == "Electricity purchased":
        return electricity_tco2e(quantity, unit, year, tables["electricity"])
    table_key = FACTOR_TABLE.get(category)
    if table_key is None:
        return None
    base = to_base(category, quantity, unit)
    factor = tables[table_key].get(year)
    if base is None or factor is None:
        return None
    return round(base * factor, 2)


def financial_year(period: str) -> str:
    """'2026-03' -> 'FY 2025-26' (April to March)."""
    year, month = map(int, period.split("-"))
    start = year if month >= 4 else year - 1
    return f"FY {start}-{(start + 1) % 100:02d}"