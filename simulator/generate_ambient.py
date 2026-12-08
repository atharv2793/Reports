
# import math
# import random
# import sqlite3
# from datetime import datetime, timedelta, timezone

# import yaml

# from simulator.ambient_model import IST_OFFSET_S, PROFILE, POLLUTANTS, STATIONS, UNITS

# CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
# DB = CFG["database"]["path"]
# DAYS = 973
# STEP = timedelta(minutes=15)
# IST = timezone(timedelta(seconds=IST_OFFSET_S))


# def main():
#     rng = random.Random(7)
#     # Each station gets its own level for each pollutant, so stations differ
#     factor = {(s, p): rng.uniform(0.70, 1.35) for s in STATIONS for p in POLLUTANTS}

#     end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
#     end = end - timedelta(minutes=end.minute % 15)
#     start = end - timedelta(days=DAYS)

#     conn = sqlite3.connect(DB)
#     conn.execute(
#         """CREATE TABLE IF NOT EXISTS ambient_15min (
#                ts TEXT NOT NULL, station TEXT NOT NULL,
#                pollutant TEXT NOT NULL, value REAL NOT NULL, unit TEXT,
#                PRIMARY KEY (ts, station, pollutant))"""
#     )
#     conn.execute("DELETE FROM ambient_15min")

#     rows, t = [], start
#     intervals = 0
#     while t < end:
#         local = t.astimezone(IST)
#         h = local.hour + local.minute / 60
#         ts = t.isoformat()
#         for s in STATIONS:
#             for p in POLLUTANTS:
#                 sp = PROFILE[p]
#                 daily = 1 + sp["swing"] * math.cos(2 * math.pi * (h - sp["peak"]) / 24)
#                 v = sp["base"] * factor[(s, p)] * daily * (1 + rng.gauss(0, sp["noise"]))
#                 rows.append((ts, s, p, round(max(v, 0.0), 4), UNITS[p]))
#         if len(rows) >= 20000:
#             conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
#             rows = []
#         t += STEP
#         intervals += 1

#     if rows:
#         conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
#     conn.commit()
#     n = conn.execute("SELECT COUNT(*) FROM ambient_15min").fetchone()[0]
#     per_pol = conn.execute(
#         "SELECT pollutant, COUNT(*) FROM ambient_15min GROUP BY pollutant ORDER BY pollutant"
#     ).fetchall()
#     conn.close()
#     print(f"Done. {intervals} intervals per station, ambient_15min now has {n:,} rows.")
#     print("Rows per pollutant:", per_pol)


# if __name__ == "__main__":
#     main()



import os
import sqlite3
import math
import random
from datetime import datetime, timedelta, timezone

import yaml

from simulator.ambient_model import IST_OFFSET_S, PROFILE, POLLUTANTS, STATIONS, UNITS

CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
LIVE_DB = CFG["database"]["path"]
BUILD_DB = "data/ambient_build.db"
DAYS = 973
STEP = timedelta(minutes=15)
IST = timezone(timedelta(seconds=IST_OFFSET_S))
CHUNK = 20000

SCHEMA = """CREATE TABLE IF NOT EXISTS ambient_15min (
    ts TEXT NOT NULL, station TEXT NOT NULL,
    pollutant TEXT NOT NULL, value REAL NOT NULL, unit TEXT,
    PRIMARY KEY (ts, station, pollutant))"""


def build_history(path: str, start: datetime, end: datetime) -> int:
    """Write ambient 15-minute values for [start, end) into a separate database file."""
    if os.path.exists(path):
        os.remove(path)
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)

    rng = random.Random(7)
    factor = {(s, p): rng.uniform(0.70, 1.35) for s in STATIONS for p in POLLUTANTS}

    rows, t, intervals = [], start, 0
    print(f"Building {DAYS} days ({len(STATIONS)} stations x {len(POLLUTANTS)} pollutants) "
          f"in {path} ...", flush=True)
    while t < end:
        local = t.astimezone(IST)
        h = local.hour + local.minute / 60
        ts = t.isoformat()
        for s in STATIONS:
            for p in POLLUTANTS:
                sp = PROFILE[p]
                daily = 1 + sp["swing"] * math.cos(2 * math.pi * (h - sp["peak"]) / 24)
                v = sp["base"] * factor[(s, p)] * daily * (1 + rng.gauss(0, sp["noise"]))
                rows.append((ts, s, p, round(max(v, 0.0), 4), UNITS[p]))
        if len(rows) >= CHUNK:
            conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
            conn.commit()
            rows = []
        t += STEP
        intervals += 1
        if intervals % 9600 == 0:  # about every 100 days
            print(f"  built {intervals:,} of {int((end - start) / STEP):,} intervals", flush=True)

    if rows:
        conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
    conn.commit()
    conn.close()
    return intervals


def copy_into_live(build_path: str, live_path: str, end_iso: str) -> int:
    """Replace old ambient history in the live database with the new build, in short locked batches."""
    live = sqlite3.connect(live_path, timeout=60)
    live.execute("PRAGMA busy_timeout = 60000")
    live.execute(SCHEMA)
    live.commit()

    # Remove old history. Live rows written during the build are at or after end_iso, so they are kept.
    live.execute("DELETE FROM ambient_15min WHERE ts < ?", (end_iso,))
    live.commit()

    src = sqlite3.connect(build_path)
    cur = src.execute("SELECT ts, station, pollutant, value, unit FROM ambient_15min")
    copied = 0
    while True:
        rows = cur.fetchmany(CHUNK)
        if not rows:
            break
        live.executemany("INSERT OR REPLACE INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
        live.commit()
        copied += len(rows)
        if copied % (CHUNK * 20) == 0:
            print(f"  copied {copied:,} rows", flush=True)
    src.close()
    live.close()
    return copied


def main():
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    end = now - timedelta(minutes=now.minute % 15)
    start = end - timedelta(days=DAYS)

    intervals = build_history(BUILD_DB, start, end)
    print(f"Build finished: {intervals:,} intervals per station.")

    print("Copying into the live database. The ambient collector can keep running.")
    copied = copy_into_live(BUILD_DB, LIVE_DB, end.isoformat())

    try:
        os.remove(BUILD_DB)
    except OSError:
        print(f"Note: could not delete {BUILD_DB}. You can delete it by hand.")

    live = sqlite3.connect(LIVE_DB)
    n = live.execute("SELECT COUNT(*) FROM ambient_15min").fetchone()[0]
    per_pol = live.execute(
        "SELECT pollutant, COUNT(*) FROM ambient_15min GROUP BY pollutant ORDER BY pollutant"
    ).fetchall()
    live.close()
    print(f"Done. Copied {copied:,} history rows. ambient_15min now has {n:,} rows.")
    print("Rows per pollutant:", per_pol)


if __name__ == "__main__":
    main()