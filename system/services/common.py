import sqlite3
from datetime import date

import pandas as pd
import yaml

IST = "Asia/Kolkata"


def settings() -> dict:
    with open("config/settings.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def connect_readonly() -> sqlite3.Connection:
    # Relative path, so it works while the project path contains spaces
    path = settings()["database"]["path"].replace("\\", "/")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def query(sql: str, params=()) -> pd.DataFrame:
    conn = connect_readonly()
    try:
        return pd.read_sql(sql, conn, params=params)
    finally:
        conn.close()


def utc_bounds(start: date | None, end: date | None) -> tuple[str | None, str | None]:
    """IST calendar dates (both inclusive) converted to UTC ISO bounds. End is exclusive."""
    lo = None
    hi = None
    if start:
        lo = pd.Timestamp(start.isoformat(), tz=IST).tz_convert("UTC").isoformat()
    if end:
        hi = (pd.Timestamp(end.isoformat(), tz=IST) + pd.Timedelta(days=1)).tz_convert("UTC").isoformat()
    return lo, hi


def clean_records(records: list[dict]) -> list[dict]:
    """Turn NaN into None and numpy numbers into plain Python numbers for JSON."""
    out = []
    for r in records:
        row = {}
        for k, v in r.items():
            if pd.isna(v):
                row[k] = None
            elif hasattr(v, "item"):
                row[k] = v.item()
            else:
                row[k] = v
        out.append(row)
    return out