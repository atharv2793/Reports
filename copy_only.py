# copy_only.py
import os
import yaml
from simulator.generate_history import copy_into_live, BUILD_DB

cfg = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
end_iso = "2026-12-07T00:00:00+00:00"  # replace with the end time printed by the failed run, if known
copied = copy_into_live(BUILD_DB, cfg["database"]["path"], end_iso)
os.remove(BUILD_DB)
print(f"Copied {copied:,} rows.")