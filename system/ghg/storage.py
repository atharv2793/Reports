import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

TABLE = "ghg_activity"
DEFAULT_FACILITY = "Main plant"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    facility    TEXT NOT NULL DEFAULT '{DEFAULT_FACILITY}',
    period      TEXT NOT NULL,      -- YYYY-MM
    scope       INTEGER NOT NULL,   -- 1, 2 or 3
    category    TEXT NOT NULL,
    quantity    REAL NOT NULL,
    unit        TEXT NOT NULL,
    source      TEXT NOT NULL,      -- ERP, Bill or Manual
    reference   TEXT,               -- bill number or ERP document number
    entered_at  TEXT NOT NULL
);
"""


def connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
    # Databases created before facility existed get the column added here
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")]
    if "facility" not in cols:
        conn.execute(
            f"ALTER TABLE {TABLE} ADD COLUMN facility TEXT NOT NULL DEFAULT '{DEFAULT_FACILITY}'"
        )
    conn.commit()
    return conn


def existing_keys(conn: sqlite3.Connection) -> set:
    """(facility, period, scope, category, reference) for every row that has a reference."""
    rows = conn.execute(
        f"SELECT facility, period, scope, category, reference FROM {TABLE} WHERE reference <> ''"
    ).fetchall()
    return set(rows)


def insert_rows(conn: sqlite3.Connection, df: pd.DataFrame) -> int:
    now = datetime.now(timezone.utc).isoformat()
    rows = [
        (r.facility, r.period, int(r.scope), r.category, float(r.quantity),
         r.unit, r.source, r.reference, now)
        for r in df.itertuples()
    ]
    conn.executemany(
        f"INSERT INTO {TABLE} "
        "(facility, period, scope, category, quantity, unit, source, reference, entered_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    return len(rows)


def read_all(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql(
        f"SELECT facility, period, scope, category, quantity, unit, source, reference, entered_at "
        f"FROM {TABLE} ORDER BY facility, period, scope, category",
        conn,
    )