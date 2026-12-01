import asyncio
import time

import yaml

from system.collector.opcua_collector import run_collector


def main():
    cfg = yaml.safe_load(open("config/settings.yaml"))
    while True:
        try:
            asyncio.run(run_collector(cfg))
        except KeyboardInterrupt:
            print("Stopped.")
            break
        except Exception as exc:
            print(f"Collector error: {exc}. Retrying in 5 s ...")
            time.sleep(5)


if __name__ == "__main__":
    main()