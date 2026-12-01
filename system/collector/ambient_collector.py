import asyncio
import sqlite3
import time
from datetime import datetime, timezone

import yaml
from asyncua import Client, ua

from simulator.ambient_model import POLLUTANTS, STATIONS, UNITS
from system.collector.aggregator import SixMinuteAggregator

TABLE = "ambient_15min"
WINDOW_S = 15 * 60

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    ts          TEXT NOT NULL,
    station     TEXT NOT NULL,
    pollutant   TEXT NOT NULL,
    value       REAL NOT NULL,
    unit        TEXT,
    PRIMARY KEY (ts, station, pollutant)
);
"""


def open_db(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
    conn.commit()
    return conn


async def run_collector(cfg: dict):
    o = cfg["ambient_opcua"]
    conn = open_db(cfg["database"]["path"])
    agg = SixMinuteAggregator(WINDOW_S)  # 15-minute window

    async with Client(url=o["client_endpoint"], timeout=15) as client:
        ns = await client.get_namespace_index(o["namespace_uri"])
        keys = [(s, p) for s in STATIONS for p in POLLUTANTS]
        nodes = [client.get_node(ua.NodeId(f"{s}.{p}", ns)) for s, p in keys]
        print(f"Connected to {o['client_endpoint']}. Reading {len(keys)} tags.")

        while True:
            t0 = time.time()
            raw = await client.read_values(nodes)
            values = dict(zip(keys, raw))

            for bucket_start, averages in agg.add(t0, values):
                rows = [
                    (bucket_start.isoformat(), s, p, round(v, 3), UNITS[p])
                    for (s, p), v in averages.items()
                ]
                conn.executemany(
                    f"INSERT OR REPLACE INTO {TABLE} VALUES (?, ?, ?, ?, ?)", rows
                )
                conn.commit()
                print(f"{bucket_start.isoformat()}  wrote {len(rows)} ambient 15-min averages")

            await asyncio.sleep(max(0.0, 1.0 - (time.time() - t0)))


def main():
    cfg = yaml.safe_load(open("config/settings.yaml"))
    while True:
        try:
            asyncio.run(run_collector(cfg))
        except KeyboardInterrupt:
            print("Stopped.")
            break
        except Exception as exc:
            print(f"Ambient collector error: {exc}. Retrying in 5 s ...")
            time.sleep(5)


if __name__ == "__main__":
    main()