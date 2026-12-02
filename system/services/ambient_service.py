import pandas as pd
import yaml

from system.services.common import IST, query, utc_bounds

AMB = yaml.safe_load(open("config/ambient_limits.yaml", encoding="utf-8"))
CATEGORY = AMB["category"]
SPEC = AMB["pollutants"]
POLLUTANTS = list(SPEC.keys())


def daily(station: str | None, pollutant: str | None, start, end) -> list[dict]:
    """Daily 24-hour means (or 8-hour maxima for O3 and CO) per station, compared with NAAQS."""
    lo, hi = utc_bounds(start, end)
    sql = "SELECT ts, station, pollutant, value FROM ambient_15min WHERE 1=1"
    params: list = []
    if station:
        sql += " AND station = ?"
        params.append(station)
    if pollutant:
        sql += " AND pollutant = ?"
        params.append(pollutant)
    if lo:
        sql += " AND ts >= ?"
        params.append(lo)
    if hi:
        sql += " AND ts < ?"
        params.append(hi)

    try:
        df = query(sql, params)
    except Exception:
        return []
    if df.empty:
        return []

    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    out = []
    for p, spec in SPEC.items():
        if pollutant and p != pollutant:
            continue
        limit = spec["limit"][CATEGORY]
        for name, g in df[df["pollutant"] == p].groupby("station"):
            s = pd.Series(g["value"].values, index=g["ts"].dt.tz_convert(IST)).sort_index()
            if spec["basis"] == "8h":
                d = s.rolling("8h", min_periods=24).mean().resample("D").max()
            else:
                d = s.resample("D").mean()
            for day, v in d.dropna().items():
                out.append({
                    "station": name,
                    "pollutant": p,
                    "day": day.strftime("%Y-%m-%d"),
                    "averaging": spec["basis"],
                    "value": round(float(v), 2),
                    "limit": float(limit),
                    "unit": spec["unit"],
                    "exceeds": bool(v > limit),
                })
    return out