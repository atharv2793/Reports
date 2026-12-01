import asyncio
import time

import yaml
from asyncua import Server, ua

from simulator.signal_model import PollutantModel

POLLUTANTS = ["PM", "SO2", "NOx"]


async def main():
    cfg = yaml.safe_load(open("config/settings.yaml"))

    server = Server()
    await server.init()
    server.set_endpoint(cfg["opcua"]["server_endpoint"])
    server.set_server_name("Foundry CEMS Simulator")
    idx = await server.register_namespace(cfg["opcua"]["namespace_uri"])

    cems = await server.nodes.objects.add_object(idx, "FoundryCEMS")

    tags, models = {}, {}
    for i, p in enumerate(POLLUTANTS):
        tags[p] = await cems.add_variable(
            ua.NodeId(p, idx), p, 0.0, varianttype=ua.VariantType.Double
        )
        models[p] = PollutantModel(p, seed=i)

    async with server:
        print(f"CEMS simulator running at {cfg['opcua']['server_endpoint']}")
        print("Tags: " + ", ".join(f"ns={idx};s={p}" for p in POLLUTANTS))
        while True:
            t0 = time.time()
            for p in POLLUTANTS:
                await tags[p].write_value(round(models[p].step(t0), 2))
            await asyncio.sleep(max(0.0, 1.0 - (time.time() - t0)))


if __name__ == "__main__":
    asyncio.run(main())