import asyncio
import time

import yaml
from asyncua import Server, ua

from simulator.ambient_model import POLLUTANTS, STATIONS, AmbientModel


async def main():
    cfg = yaml.safe_load(open("config/settings.yaml"))["ambient_opcua"]

    server = Server()
    await server.init()
    server.set_endpoint(cfg["server_endpoint"])
    server.set_server_name("Ambient Air Simulator")
    idx = await server.register_namespace(cfg["namespace_uri"])

    root = await server.nodes.objects.add_object(idx, "AmbientAir")

    tags, models = {}, {}
    seed = 0
    for s in STATIONS:
        station_obj = await root.add_object(idx, s)
        for p in POLLUTANTS:
            node_id = ua.NodeId(f"{s}.{p}", idx)
            tags[(s, p)] = await station_obj.add_variable(
                node_id, p, 0.0, varianttype=ua.VariantType.Double
            )
            models[(s, p)] = AmbientModel(s, p, seed=seed)
            seed += 1

    async with server:
        print(f"Ambient simulator running at {cfg['server_endpoint']}")
        print(f"{len(STATIONS)} stations x {len(POLLUTANTS)} pollutants = {len(tags)} tags")
        while True:
            t0 = time.time()
            for key, var in tags.items():
                await var.write_value(round(models[key].step(t0), 3))
            await asyncio.sleep(max(0.0, 1.0 - (time.time() - t0)))


if __name__ == "__main__":
    asyncio.run(main())