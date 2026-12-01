# import sqlite3
# from pathlib import Path

# TABLE = "avg_15min"

# SCHEMA = f"""
# CREATE TABLE IF NOT EXISTS {TABLE} (
#     ts          TEXT NOT NULL,
#     pollutant   TEXT NOT NULL,
#     value       REAL NOT NULL,
#     limit_value REAL,
#     status      TEXT,
#     PRIMARY KEY (ts, pollutant)
# );
# """


# def init_db(path: str) -> sqlite3.Connection:
#     Path(path).parent.mkdir(parents=True, exist_ok=True)
#     conn = sqlite3.connect(path)
#     conn.execute(SCHEMA)
#     conn.commit()
#     return conn


# def insert_rows(conn: sqlite3.Connection, rows: list[tuple]) -> None:
#     conn.executemany(f"INSERT OR REPLACE INTO {TABLE} VALUES (?, ?, ?, ?, ?)", rows)
#     conn.commit()


import sqlite3
from pathlib import Path

TABLE = "avg_15min"
ELEC_TABLE = "electricity_monthly"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    ts          TEXT NOT NULL,
    pollutant   TEXT NOT NULL,
    value       REAL NOT NULL,
    limit_value REAL,
    status      TEXT,
    PRIMARY KEY (ts, pollutant)
);
"""

ELEC_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {ELEC_TABLE} (
    month TEXT PRIMARY KEY,
    mwh   REAL NOT NULL,
    note  TEXT
);
"""


def init_db(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
    conn.execute(ELEC_SCHEMA)
    conn.commit()
    return conn


def insert_rows(conn: sqlite3.Connection, rows: list[tuple]) -> None:
    conn.executemany(f"INSERT OR REPLACE INTO {TABLE} VALUES (?, ?, ?, ?, ?)", rows)
    conn.commit()


def upsert_electricity(conn: sqlite3.Connection, month: str, mwh: float, note: str) -> None:
    """Save or replace the electricity consumed for one month (YYYY-MM)."""
    conn.execute(
        f"INSERT OR REPLACE INTO {ELEC_TABLE} (month, mwh, note) VALUES (?, ?, ?)",
        (month, mwh, note),
    )
    conn.commit()


def read_electricity(conn: sqlite3.Connection) -> list[tuple]:
    return conn.execute(
        f"SELECT month, mwh, note FROM {ELEC_TABLE} ORDER BY month"
    ).fetchall()