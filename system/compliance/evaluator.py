# from datetime import datetime
# from pathlib import Path

# import yaml

# LIMITS_PATH = "config/limits.yaml"
# SELECTION_PATH = Path("config/selected_furnace.txt")


# def load_all_furnaces(path: str = LIMITS_PATH) -> dict:
#     """Return {furnace_name: {'PM': x, 'SO2': y, 'NOx': z}}."""
#     return yaml.safe_load(open(path))["furnaces"]


# def get_selected_furnace(path: str = LIMITS_PATH) -> str:
#     """Use the saved UI selection if present, otherwise the default in limits.yaml."""
#     if SELECTION_PATH.exists():
#         name = SELECTION_PATH.read_text().strip()
#         if name in load_all_furnaces(path):
#             return name
#     return yaml.safe_load(open(path))["selected_furnace"]


# def set_selected_furnace(name: str) -> None:
#     SELECTION_PATH.parent.mkdir(parents=True, exist_ok=True)
#     SELECTION_PATH.write_text(name)


# def load_limits(path: str = LIMITS_PATH) -> dict:
#     """Return the limits for the currently selected furnace."""
#     return load_all_furnaces(path)[get_selected_furnace(path)]


# def evaluate(value: float, limit: float | None, warn_ratio: float = 0.9) -> str:
#     if limit is None:
#         return "N/A"
#     if value > limit:
#         return "CONTRAVENTION"
#     if value >= warn_ratio * limit:
#         return "WARNING"
#     return "NORMAL"


# def build_rows(bucket_start: datetime, averages: dict, limits: dict) -> list[tuple]:
#     """Convert one 15-minute bucket into database rows."""
#     ts = bucket_start.isoformat()
#     rows = []
#     for pollutant, value in averages.items():
#         limit = limits.get(pollutant)
#         rows.append((ts, pollutant, round(value, 2), limit, evaluate(value, limit)))
#     return rows

from datetime import datetime

from system.compliance.industries import (
    get_selection,
    load_industries,
    selected_info,
    selected_processes,
    set_selection,
)


def load_all_furnaces(path=None) -> dict:
    """{process_key: {'PM','SO2','NOx'}} for the selected industry. Name kept for compatibility."""
    return selected_processes()


def get_selected_furnace(path=None):
    """Process key of the selected industry. Name kept for compatibility."""
    return get_selection()[1]


def set_selected_furnace(name: str) -> None:
    ind, _ = get_selection()
    set_selection(ind, name)


def load_limits(path=None) -> dict:
    """PM, SO2, NOx limits for the selected industry and process. Used by the collectors."""
    return selected_info()["limits"]


def evaluate(value: float, limit: float | None, warn_ratio: float = 0.9) -> str:
    if limit is None:
        return "N/A"
    if value > limit:
        return "CONTRAVENTION"
    if value >= warn_ratio * limit:
        return "WARNING"
    return "NORMAL"


def build_rows(bucket_start: datetime, averages: dict, limits: dict) -> list[tuple]:
    """Convert one 15-minute bucket into database rows."""
    ts = bucket_start.isoformat()
    rows = []
    for pollutant, value in averages.items():
        limit = limits.get(pollutant)
        rows.append((ts, pollutant, round(value, 2), limit, evaluate(value, limit)))
    return rows