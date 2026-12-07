"""Operator-defined industries and processes, saved as YAML in config/industries/."""
import re
from datetime import datetime
from pathlib import Path

import yaml

from system.compliance.industries import INDUSTRY_DIR, POLLUTANTS

PREFIX = "custom_"
VERIFIED = "operator_entered"
BASIS_OPTIONS = ["24-hour", "8-hour", "1-hour", "Daily", "Annual", "Other (see source)"]


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
    return s or "item"


def _read(path: Path) -> dict:
    return yaml.safe_load(open(path, encoding="utf-8")) or {}


def _write(path: Path, cfg: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)


def parse_limit(text: str):
    """Blank means no limit. Returns a float, None, or raises ValueError with a readable message."""
    t = (text or "").strip().replace(",", "")
    if t == "":
        return None
    try:
        v = float(t)
    except ValueError:
        raise ValueError(f"'{text}' is not a number. Enter a value such as 150, or leave it blank.")
    if v <= 0:
        raise ValueError("Limits must be greater than zero.")
    return v


def save_process(industry_name, process_name, limits, basis, source, entered_by) -> Path:
    industry_name = industry_name.strip()
    process_name = process_name.strip()
    source = source.strip()
    entered_by = entered_by.strip() or "operator"

    if not industry_name:
        raise ValueError("Enter the industry or factory name.")
    if not process_name:
        raise ValueError("Enter the process name.")
    if not source:
        raise ValueError(
            "Enter the source of the limits (consent number and clause, or notification and date). "
            "It is required for audit."
        )
    if not any(limits.get(p) is not None for p in POLLUTANTS):
        raise ValueError("Enter at least one limit (PM, SO2 or NOx).")

    path = INDUSTRY_DIR / f"{PREFIX}{slugify(industry_name)}.yaml"
    cfg = _read(path) if path.exists() else {}
    if not cfg:
        cfg = {
            "industry": f"{industry_name} (operator-defined)",
            "status": "operator_defined",
            "standard_source": "Operator-entered limits. The source is stated for each process.",
            "processes": {},
        }

    key = slugify(process_name)
    if key in cfg.get("processes", {}):
        raise ValueError(
            f"Process '{process_name}' already exists for this industry. "
            "Use a different name, or delete the existing entry first."
        )

    cfg.setdefault("processes", {})[key] = {
        "label": process_name,
        "limits": {p: limits.get(p) for p in POLLUTANTS},
        "verified": VERIFIED,
        "notes": (
            f"Source: {source}. Averaging: {basis}. "
            f"Entered by {entered_by} on {datetime.now():%d %b %Y %H:%M}."
        ),
    }
    _write(path, cfg)
    return path


def list_entries() -> list:
    rows = []
    for path in sorted(INDUSTRY_DIR.glob(f"{PREFIX}*.yaml")):
        cfg = _read(path)
        for key, pv in (cfg.get("processes") or {}).items():
            pv = pv or {}
            lim = pv.get("limits") or {}
            rows.append({
                "file": path.stem,
                "key": key,
                "industry": cfg.get("industry", path.stem),
                "process": pv.get("label", key),
                "PM": lim.get("PM"),
                "SO2": lim.get("SO2"),
                "NOx": lim.get("NOx"),
                "notes": pv.get("notes", ""),
            })
    return rows


def delete_process(file_stem: str, process_key: str) -> None:
    """Delete one operator-entered process. Built-in files are never touched."""
    if not file_stem.startswith(PREFIX):
        raise ValueError("Only operator-defined entries can be deleted here.")
    path = INDUSTRY_DIR / f"{file_stem}.yaml"
    cfg = _read(path)
    procs = cfg.get("processes") or {}
    procs.pop(process_key, None)
    if procs:
        cfg["processes"] = procs
        _write(path, cfg)
    else:
        path.unlink(missing_ok=True)