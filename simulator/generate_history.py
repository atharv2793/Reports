# from datetime import datetime, timedelta, timezone

# import yaml

# from simulator.signal_model import PollutantModel
# from system.compliance.evaluator import build_rows, load_limits
# from system.storage.database import TABLE, init_db, insert_rows

# POLLUTANTS = ["PM", "SO2", "NOx"]
# # DAYS = 365
# DAYS = 973
# WINDOW_S = 15 * 60  # 15 minutes


# def main():
#     cfg = yaml.safe_load(open("config/settings.yaml"))
#     limits = load_limits()
#     conn = init_db(cfg["database"]["path"])

#     # Align the end of history to a 15-minute boundary
#     now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
#     end = now - timedelta(minutes=now.minute % 15)
#     start = end - timedelta(days=DAYS)
#     start_epoch = start.timestamp()

#     models = {p: PollutantModel(p, seed=100 + i) for i, p in enumerate(POLLUTANTS)}
#     sums = {p: 0.0 for p in POLLUTANTS}
#     count = 0
#     batch = []

#     total_seconds = DAYS * 86400
#     print(f"Generating {DAYS} days ({total_seconds:,} seconds) ...")

#     for s in range(total_seconds):
#         t = start_epoch + s
#         for p in POLLUTANTS:
#             sums[p] += models[p].step(t)
#         count += 1

#         if count == WINDOW_S:
#             bucket_start = start + timedelta(seconds=s + 1 - WINDOW_S)
#             avgs = {p: sums[p] / WINDOW_S for p in POLLUTANTS}
#             batch.extend(build_rows(bucket_start, avgs, limits))
#             sums = {p: 0.0 for p in POLLUTANTS}
#             count = 0

#             if len(batch) >= 3000:
#                 insert_rows(conn, batch)
#                 batch = []

#     if batch:
#         insert_rows(conn, batch)

#     n = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
#     print(f"Done. {TABLE} now has {n:,} rows.")
#     conn.close()


# if __name__ == "__main__":
#     main()


import os
import sqlite3
from datetime import datetime, timedelta, timezone

import yaml

from simulator.signal_model import PollutantModel
from system.compliance.evaluator import build_rows, load_limits
from system.storage.database import init_db, insert_rows

POLLUTANTS = ["PM", "SO2", "NOx"]
DAYS = 973
WINDOW_S = 15 * 60          # 15 minutes
BUILD_DB = "data/history_build.db"
CHUNK = 20000               # rows per copy batch; each batch holds the lock only briefly


def build_history(path: str, start: datetime, end: datetime, limits: dict) -> int:
    """Write 15-minute averages for [start, end) into a separate database file."""
    if os.path.exists(path):
        os.remove(path)
    conn = init_db(path)

    models = {p: PollutantModel(p, seed=100 + i) for i, p in enumerate(POLLUTANTS)}
    start_epoch = start.timestamp()
    total_seconds = int((end - start).total_seconds())
    sums = {p: 0.0 for p in POLLUTANTS}
    count = 0
    batch = []
    windows = 0

    print(f"Building {DAYS} days ({total_seconds:,} seconds) in {path} ...")
    for s in range(total_seconds):
        t = start_epoch + s
        for p in POLLUTANTS:
            sums[p] += models[p].step(t)
        count += 1

        if count == WINDOW_S:
            bucket_start = start + timedelta(seconds=s + 1 - WINDOW_S)
            avgs = {p: sums[p] / WINDOW_S for p in POLLUTANTS}
            batch.extend(build_rows(bucket_start, avgs, limits))
            windows += 1
            sums = {p: 0.0 for p in POLLUTANTS}
            count = 0
            if len(batch) >= 3000:
                insert_rows(conn, batch)
                batch = []

    if batch:
        insert_rows(conn, batch)
    conn.close()
    return windows


def copy_into_live(build_path: str, live_path: str, end_iso: str) -> int:
    """Replace old history in the live database with the new build, in short locked batches."""
    live = init_db(live_path)
    live.execute("PRAGMA busy_timeout = 60000")

    # Remove old history: everything before the end of the new build.
    # Live rows written during the build are at or after this time, so they are kept.
    live.execute("DELETE FROM avg_15min WHERE ts < ?", (end_iso,))
    live.commit()

    src = sqlite3.connect(build_path)
    cur = src.execute("SELECT ts, pollutant, value, limit_value, status FROM avg_15min")
    copied = 0
    while True:
        rows = cur.fetchmany(CHUNK)
        if not rows:
            break
        live.executemany("INSERT OR REPLACE INTO avg_15min VALUES (?, ?, ?, ?, ?)", rows)
        live.commit()
        copied += len(rows)
        print(f"  copied {copied:,} rows", flush=True)
    src.close()
    live.close()
    return copied


def main():
    cfg = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
    live_path = cfg["database"]["path"]
    limits = load_limits()

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    end = now - timedelta(minutes=now.minute % 15)
    start = end - timedelta(days=DAYS)

    windows = build_history(BUILD_DB, start, end, limits)
    print(f"Build finished: {windows:,} windows.")

    print("Copying into the live database. The collectors can keep running.")
    copied = copy_into_live(BUILD_DB, live_path, end.isoformat())

    try:
        os.remove(BUILD_DB)
    except OSError:
        print(f"Note: could not delete {BUILD_DB}. You can delete it by hand.")

    live = sqlite3.connect(live_path)
    n = live.execute("SELECT COUNT(*) FROM avg_15min").fetchone()[0]
    live.close()
    print(f"Done. Copied {copied:,} history rows. avg_15min now has {n:,} rows.")


if __name__ == "__main__":
    main()