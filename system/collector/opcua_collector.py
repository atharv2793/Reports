import asyncio
import time

from asyncua import Client, ua

from system.collector.aggregator import SixMinuteAggregator
from system.compliance.evaluator import build_rows, load_limits
from system.storage.database import init_db, insert_rows

POLLUTANTS = ["PM", "SO2", "NOx"]

async def run_collector(cfg: dict):
    limits = load_limits()
    conn = init_db(cfg["database"]["path"])
    agg = SixMinuteAggregator(cfg["window_minutes"] * 60)
    interval = cfg["opcua"]["poll_interval_s"]

    async with Client(url=cfg["opcua"]["client_endpoint"]) as client:
        ns = await client.get_namespace_index(cfg["opcua"]["namespace_uri"])
        nodes = [client.get_node(ua.NodeId(p, ns)) for p in POLLUTANTS]
        print(f"Connected to OPC UA server. Limits in use: {limits}")

        while True:
            t0 = time.time()
            raw = await client.read_values(nodes)
            values = dict(zip(POLLUTANTS, raw))

            for bucket_start, averages in agg.add(t0, values):
                rows = build_rows(bucket_start, averages, limits)
                insert_rows(conn, rows)
                summary = ", ".join(f"{p}={averages[p]:.1f}" for p in POLLUTANTS)
                print(f"{bucket_start.isoformat()}  6-min avg: {summary}")

            await asyncio.sleep(max(0.0, interval - (time.time() - t0)))