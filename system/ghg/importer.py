import re

import pandas as pd

from system.ghg.storage import DEFAULT_FACILITY


UNITS = ["t", "kg", "kWh", "MWh", "L", "m3", "m2", "km", "vehicle_km", "tkm", "pkm", "night", "INR", "tCO2e", "GJ", "TRh", "SCM", "MMBtu"]
UNIT_MAP = {u.lower(): u for u in UNITS}
SOURCES = ["ERP", "Bill", "Manual"]
REQUIRED = ["period", "scope", "category", "quantity", "unit", "source"]
COLUMNS = ["facility", "period", "scope", "category", "quantity", "unit", "source", "reference"]
PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

TEMPLATE_CSV = """facility,period,scope,category,quantity,unit,source,reference
Main plant,2025-04,2,Electricity purchased,95000,kWh,Bill,BILL-APR25
Plant 2,2025-04,2,Electricity purchased,62000,kWh,Bill,BILL-P2-APR25
Main plant,2025-04,1,Coal,120,t,ERP,ERP-DOC-001
Main plant,2025-04,3,Raw materials,40,t,ERP,ERP-DOC-002
"""


def read_upload(f) -> pd.DataFrame:
    """Read an uploaded CSV or Excel file with every cell as text, so nothing is guessed."""
    if f.name.lower().endswith(".xlsx"):
        return pd.read_excel(f, dtype=str)
    return pd.read_csv(f, dtype=str)


def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Return (clean rows, error messages). Row numbers count the header as row 1."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return df.iloc[0:0], [f"Missing columns: {', '.join(missing)}"]

    d = df.copy()
    if "facility" not in d.columns:
        d["facility"] = ""
    if "reference" not in d.columns:
        d["reference"] = ""

    d["facility"] = d["facility"].fillna("").astype(str).str.strip().replace("", DEFAULT_FACILITY)
    d["reference"] = d["reference"].fillna("").astype(str).str.strip()
    d["period"] = d["period"].astype(str).str.strip()
    d["category"] = d["category"].astype(str).str.strip()
    d["unit"] = d["unit"].astype(str).str.strip().str.lower().map(UNIT_MAP)
    d["source"] = d["source"].astype(str).str.strip()
    d["scope"] = pd.to_numeric(d["scope"], errors="coerce")
    d["quantity"] = pd.to_numeric(d["quantity"], errors="coerce")

    errors = []
    for i, r in d.iterrows():
        row = i + 2
        if not PERIOD_RE.match(r["period"]):
            errors.append(f"Row {row}: period '{r['period']}' must be YYYY-MM")
        if r["scope"] not in (1, 2, 3):
            errors.append(f"Row {row}: scope must be 1, 2 or 3")
        if not r["category"]:
            errors.append(f"Row {row}: category is empty")
        if pd.isna(r["quantity"]):
            errors.append(f"Row {row}: quantity must be a number")
        elif r["quantity"] < 0:
            errors.append(f"Row {row}: quantity cannot be negative")
        if pd.isna(r["unit"]):
            errors.append(f"Row {row}: unit must be one of {', '.join(UNITS)}")
        if r["source"] not in SOURCES:
            errors.append(f"Row {row}: source must be ERP, Bill or Manual")

    d["scope"] = d["scope"].fillna(0).astype(int)
    d["quantity"] = d["quantity"].fillna(0.0)
    return d[COLUMNS].reset_index(drop=True), errors