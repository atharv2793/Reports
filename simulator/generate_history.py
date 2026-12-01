from datetime import datetime, timedelta, timezone

import yaml

from simulator.signal_model import PollutantModel
from system.compliance.evaluator import build_rows, load_limits
from system.storage.database import TABLE, init_db, insert_rows

POLLUTANTS = ["PM", "SO2", "NOx"]
# DAYS = 365
DAYS = 973
WINDOW_S = 15 * 60  # 15 minutes


def main():
    cfg = yaml.safe_load(open("config/settings.yaml"))
    limits = load_limits()
    conn = init_db(cfg["database"]["path"])

    # Align the end of history to a 15-minute boundary
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    end = now - timedelta(minutes=now.minute % 15)
    start = end - timedelta(days=DAYS)
    start_epoch = start.timestamp()

    models = {p: PollutantModel(p, seed=100 + i) for i, p in enumerate(POLLUTANTS)}
    sums = {p: 0.0 for p in POLLUTANTS}
    count = 0
    batch = []

    total_seconds = DAYS * 86400
    print(f"Generating {DAYS} days ({total_seconds:,} seconds) ...")

    for s in range(total_seconds):
        t = start_epoch + s
        for p in POLLUTANTS:
            sums[p] += models[p].step(t)
        count += 1

        if count == WINDOW_S:
            bucket_start = start + timedelta(seconds=s + 1 - WINDOW_S)
            avgs = {p: sums[p] / WINDOW_S for p in POLLUTANTS}
            batch.extend(build_rows(bucket_start, avgs, limits))
            sums = {p: 0.0 for p in POLLUTANTS}
            count = 0

            if len(batch) >= 3000:
                insert_rows(conn, batch)
                batch = []

    if batch:
        insert_rows(conn, batch)

    n = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    print(f"Done. {TABLE} now has {n:,} rows.")
    conn.close()


if __name__ == "__main__":
    main()