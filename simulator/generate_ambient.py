# import math
# import random
# import sqlite3
# from datetime import datetime, timedelta, timezone

# import yaml

# CFG = yaml.safe_load(open("config/settings.yaml"))
# DB = CFG["database"]["path"]
# DAYS = 30
# STEP = timedelta(minutes=15)
# IST = timezone(timedelta(hours=5, minutes=30))
# STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4", "Station 5"]

# # base level, daily swing (fraction), hour of daily peak (IST), random noise (fraction), unit
# PROFILE = {
#     "PM2.5": dict(base=45.0, swing=0.25, peak=9,  noise=0.15, unit="µg/m³"),
#     "PM10":  dict(base=95.0, swing=0.25, peak=9,  noise=0.15, unit="µg/m³"),
#     "SO2":   dict(base=28.0, swing=0.15, peak=10, noise=0.20, unit="µg/m³"),
#     "NO2":   dict(base=38.0, swing=0.30, peak=8,  noise=0.15, unit="µg/m³"),
#     "O3":    dict(base=55.0, swing=0.40, peak=15, noise=0.10, unit="µg/m³"),
#     "CO":    dict(base=1.0,  swing=0.30, peak=8,  noise=0.20, unit="mg/m³"),
#     "NH3":   dict(base=25.0, swing=0.10, peak=12, noise=0.20, unit="µg/m³"),
# }


# def main():
#     rng = random.Random(7)
#     # Each station gets its own level for each pollutant, so stations differ
#     factor = {
#         (s, p): rng.uniform(0.70, 1.35) for s in STATIONS for p in PROFILE
#     }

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
#         hour = t.astimezone(IST)
#         h = hour.hour + hour.minute / 60
#         ts = t.isoformat()
#         for s in STATIONS:
#             for p, sp in PROFILE.items():
#                 daily = 1 + sp["swing"] * math.cos(2 * math.pi * (h - sp["peak"]) / 24)
#                 v = sp["base"] * factor[(s, p)] * daily * (1 + rng.gauss(0, sp["noise"]))
#                 rows.append((ts, s, p, round(max(v, 0.0), 3), sp["unit"]))
#         if len(rows) >= 20000:
#             conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
#             rows = []
#         t += STEP
#         intervals += 1

#     if rows:
#         conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
#     conn.commit()
#     n = conn.execute("SELECT COUNT(*) FROM ambient_15min").fetchone()[0]
#     conn.close()
#     print(f"Done. {intervals} intervals per station, ambient_15min now has {n:,} rows.")


# if __name__ == "__main__":
#     main()

import math
import random
import sqlite3
from datetime import datetime, timedelta, timezone

import yaml

from simulator.ambient_model import IST_OFFSET_S, PROFILE, POLLUTANTS, STATIONS, UNITS

CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
DB = CFG["database"]["path"]
DAYS = 973
STEP = timedelta(minutes=15)
IST = timezone(timedelta(seconds=IST_OFFSET_S))


def main():
    rng = random.Random(7)
    # Each station gets its own level for each pollutant, so stations differ
    factor = {(s, p): rng.uniform(0.70, 1.35) for s in STATIONS for p in POLLUTANTS}

    end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    end = end - timedelta(minutes=end.minute % 15)
    start = end - timedelta(days=DAYS)

    conn = sqlite3.connect(DB)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ambient_15min (
               ts TEXT NOT NULL, station TEXT NOT NULL,
               pollutant TEXT NOT NULL, value REAL NOT NULL, unit TEXT,
               PRIMARY KEY (ts, station, pollutant))"""
    )
    conn.execute("DELETE FROM ambient_15min")

    rows, t = [], start
    intervals = 0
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
        if len(rows) >= 20000:
            conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
            rows = []
        t += STEP
        intervals += 1

    if rows:
        conn.executemany("INSERT INTO ambient_15min VALUES (?, ?, ?, ?, ?)", rows)
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM ambient_15min").fetchone()[0]
    per_pol = conn.execute(
        "SELECT pollutant, COUNT(*) FROM ambient_15min GROUP BY pollutant ORDER BY pollutant"
    ).fetchall()
    conn.close()
    print(f"Done. {intervals} intervals per station, ambient_15min now has {n:,} rows.")
    print("Rows per pollutant:", per_pol)


if __name__ == "__main__":
    main()