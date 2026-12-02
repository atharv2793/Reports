import pandas as pd

from system.ghg.calc import financial_year, load_factors, to_mwh
from system.ghg.scope3 import DIRECT_UNIT, activity_options, load_scope3, make_label, tco2e
from system.services.common import clean_records, query

REGISTER_COLS = ["facility", "period", "scope", "category", "quantity", "unit", "source", "reference"]


def _register(scope: int, facility: str | None = None) -> pd.DataFrame:
    sql = f"SELECT {', '.join(REGISTER_COLS)} FROM ghg_activity WHERE scope = ?"
    params: list = [scope]
    if facility:
        sql += " AND facility = ?"
        params.append(facility)
    try:
        return query(sql, params)
    except Exception:
        return pd.DataFrame(columns=REGISTER_COLS)


def scope2_monthly(year: int, facility: str | None = None) -> list[dict]:
    df = _register(2, facility)
    df = df[df["category"] == "Electricity purchased"].copy()
    if df.empty:
        return []
    df = df[df["period"].str[:4].astype(int) == year]
    if df.empty:
        return []

    factor = load_factors().get(year)
    df["mwh"] = [to_mwh(q, u) or 0.0 for q, u in zip(df["quantity"], df["unit"])]
    out = df.groupby(["facility", "period"], as_index=False)["mwh"].sum()
    out = out.rename(columns={"period": "month"})
    out["mwh"] = out["mwh"].round(3)
    out["factor"] = factor
    out["tco2e"] = (out["mwh"] * factor).round(3) if factor is not None else None
    return clean_records(out.to_dict("records"))


def scope3_totals(fy: str | None = None, category: str | None = None) -> list[dict]:
    label_act = {make_label(n, k): a for n, k, a in activity_options(load_scope3())}
    df = _register(3)
    if df.empty:
        return []
    df = df.assign(fy=df["period"].apply(financial_year))
    if fy:
        df = df[df["fy"] == fy]
    if category:
        df = df[df["category"] == category]
    if df.empty:
        return []

    status, values = [], []
    for r in df.itertuples():
        act = label_act.get(r.category)
        if act is None:
            status.append("unmapped")
            values.append(None)
            continue
        if act["unit"] != r.unit:
            status.append("unit_mismatch")
            values.append(None)
            continue
        if act["unit"] == DIRECT_UNIT:
            status.append("reported")
        elif act.get("factor") is None:
            status.append("factor_missing")
            values.append(None)
            continue
        else:
            status.append("approved")
        values.append(tco2e(r.quantity, r.unit, act))

    df = df.assign(status=status, tco2e=values)
    out = df.groupby(["fy", "category", "unit", "status"], as_index=False).agg(
        quantity=("quantity", "sum"), tco2e=("tco2e", "sum")
    )
    # Only approved and reported figures are totals. Everything else is blank.
    out.loc[~out["status"].isin(["approved", "reported"]), "tco2e"] = None
    out["quantity"] = out["quantity"].round(2)
    out["tco2e"] = out["tco2e"].round(2)
    return clean_records(out.to_dict("records"))


def factor_status() -> dict:
    grid = load_factors()
    rows = []
    for n, k, a in activity_options(load_scope3()):
        if a["unit"] == DIRECT_UNIT:
            state = "reported"
        elif a.get("factor") is None:
            state = "missing"
        else:
            state = "set"
        rows.append({
            "category": n,
            "activity": k,
            "unit": a["unit"],
            "factor": a.get("factor"),
            "factor_unit": a.get("factor_unit"),
            "status": state,
        })
    return {
        "electricity_grid_tco2e_per_mwh": {str(y): f for y, f in grid.items()},
        "scope3": rows,
    }