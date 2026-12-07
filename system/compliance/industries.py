"""Industry and process emission limits, read from config/industries/*.yaml."""
from pathlib import Path

import yaml

INDUSTRY_DIR = Path("config/industries")
SELECTION_PATH = Path("config/selected_industry.txt")
LEGACY_PATH = Path("config/limits.yaml")
POLLUTANTS = ["PM", "SO2", "NOx"]
DEFAULT_INDUSTRY = "foundry"


def _limits(raw) -> dict:
    raw = raw or {}
    out = {}
    for p in POLLUTANTS:
        v = raw.get(p)
        out[p] = None if v is None else float(v)
    return out


def load_industries() -> dict:
    """{industry_key: {label, status, source, processes: {proc_key: {label, limits, verified, notes}}}}"""
    out = {}
    if INDUSTRY_DIR.exists():
        for path in sorted(INDUSTRY_DIR.glob("*.yaml")):
            cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
            procs = {}
            for pk, pv in (cfg.get("processes") or {}).items():
                pv = pv or {}
                procs[pk] = {
                    "label": pv.get("label", pk),
                    "limits": _limits(pv.get("limits")),
                    "verified": str(pv.get("verified", "unknown")),
                    "notes": pv.get("notes", ""),
                }
            out[path.stem] = {
                "label": cfg.get("industry", path.stem),
                "status": cfg.get("status", "schedule_i"),
                "source": cfg.get("standard_source") or cfg.get("limit_source") or "",
                "processes": procs,
            }
    if not out and LEGACY_PATH.exists():
        # Fallback: the old single-foundry file, so nothing breaks if the folder is empty
        cfg = yaml.safe_load(open(LEGACY_PATH, encoding="utf-8")) or {}
        procs = {
            pk: {"label": pk.replace("_", " ").capitalize(), "limits": _limits(v),
                 "verified": "legacy", "notes": ""}
            for pk, v in (cfg.get("furnaces") or {}).items()
        }
        out["foundry"] = {"label": "Foundry (legacy limits.yaml)", "status": "legacy",
                          "source": "config/limits.yaml", "processes": procs}
    return out


def _valid(industries, ind, proc) -> bool:
    return ind in industries and proc in industries[ind]["processes"]


def get_selection(industries: dict | None = None) -> tuple:
    """(industry_key, process_key) currently selected, with a safe default."""
    industries = industries if industries is not None else load_industries()
    if not industries:
        return None, None
    stored = SELECTION_PATH.read_text(encoding="utf-8").strip() if SELECTION_PATH.exists() else ""
    if ":" in stored:
        ind, proc = stored.split(":", 1)
        if _valid(industries, ind, proc):
            return ind, proc
    ind = DEFAULT_INDUSTRY if DEFAULT_INDUSTRY in industries else next(iter(industries))
    procs = list(industries[ind]["processes"].keys())
    return ind, (procs[0] if procs else None)


def set_selection(industry: str, process: str) -> None:
    SELECTION_PATH.parent.mkdir(parents=True, exist_ok=True)
    SELECTION_PATH.write_text(f"{industry}:{process}", encoding="utf-8")


def selected_processes(industries: dict | None = None) -> dict:
    """{process_key: limits} for the selected industry."""
    industries = industries if industries is not None else load_industries()
    ind, _ = get_selection(industries)
    if ind is None:
        return {}
    return {pk: pv["limits"] for pk, pv in industries[ind]["processes"].items()}


def selected_info(industries: dict | None = None) -> dict:
    """Everything the app needs about the current selection, including limits and verification."""
    industries = industries if industries is not None else load_industries()
    ind, proc = get_selection(industries)
    if ind is None or proc is None:
        return {"industry": ind, "process": proc, "label": "No process selected",
                "verified": "none", "source": "", "limits": {p: None for p in POLLUTANTS}}
    ind_info = industries[ind]
    pv = ind_info["processes"][proc]
    return {
        "industry": ind,
        "process": proc,
        "label": f"{ind_info['label']} - {pv['label']}",
        "verified": pv["verified"],
        "source": ind_info["source"],
        "limits": pv["limits"],
    }