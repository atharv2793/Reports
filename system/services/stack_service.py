from datetime import date

import pandas as pd

from system.compliance.evaluator import evaluate, get_selected_furnace, load_all_furnaces
from system.services.common import IST, clean_records, query, settings, utc_bounds

POLLUTANTS = ["PM", "SO2", "NOx"]
INTERVAL_H = 0.25  # each stored value is a 15-minute average


def _limits() -> dict:
    return load_all_furnaces()[get_selected_furnace()]


def _month_bounds(ym: str) -> tuple[str, str]:
    """Return UTC ISO bounds for one IST calendar month. End is exclusive."""
    start = pd.Timestamp(f"{ym}-01", tz=IST)
    end = start + pd.DateOffset(months=1)
    return start.tz_convert("UTC").isoformat(), end.tz_convert("UTC").isoformat()


def readings(pollutant: str, start: date | None, end: date | None, limit: int) -> list[dict]:
    lo, hi = utc_bounds(start, end)
    sql = "SELECT ts, pollutant, value FROM avg_15min WHERE pollutant = ?"
    params: list = [pollutant]
    if lo:
        sql += " AND ts >= ?"
        params.append(lo)
    if hi:
        sql += " AND ts < ?"
        params.append(hi)
    sql += " ORDER BY ts LIMIT ?"
    params.append(limit)

    df = query(sql, params)
    lim = _limits().get(pollutant)
    df["limit_value"] = lim
    df["status"] = [evaluate(v, lim) for v in df["value"]]
    return clean_records(df.to_dict("records"))


def summary(year: int, month: int) -> list[dict]:
    lo, hi = _month_bounds(f"{year:04d}-{month:02d}")
    df = query("SELECT pollutant, value FROM avg_15min WHERE ts >= ? AND ts < ?", [lo, hi])
    if df.empty:
        return []

    limits = _limits()
    out = []
    for p in POLLUTANTS:
        d = df.loc[df["pollutant"] == p, "value"]
        if d.empty:
            continue
        lim = limits.get(p)
        out.append({
            "pollutant": p,
            "limit": lim,
            "mean": round(float(d.mean()), 2),
            "max": round(float(d.max()), 2),
            "intervals": int(len(d)),
            "over_limit_intervals": int((d > lim).sum()) if lim is not None else None,
            "warning_intervals": int(((d >= 0.9 * lim) & (d <= lim)).sum()) if lim is not None else None,
        })
    return out


def tonnes(from_month: str, to_month: str) -> dict:
    flow = settings()["stack"]["flue_gas_flow_nm3_per_hr"]
    lo, _ = _month_bounds(from_month)
    _, hi = _month_bounds(to_month)
    df = query("SELECT ts, pollutant, value FROM avg_15min WHERE ts >= ? AND ts < ?", [lo, hi])
    if df.empty:
        return {"flue_gas_flow_nm3_per_hr": flow, "rows": []}

    local = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(IST)
    fy_start = local.dt.year.where(local.dt.month >= 4, local.dt.year - 1)
    df = df.assign(
        fy=[f"FY {y}-{(y + 1) % 100:02d}" for y in fy_start],
        tonnes=df["value"] * flow * INTERVAL_H / 1e9,
    )
    out = df.groupby(["fy", "pollutant"], as_index=False)["tonnes"].sum()
    out["tonnes"] = out["tonnes"].round(2)
    return {"flue_gas_flow_nm3_per_hr": flow, "rows": clean_records(out.to_dict("records"))}