"""Operator-defined industries and processes, saved as YAML in config/industries/."""
import math
import re
from datetime import datetime
from pathlib import Path

import yaml

from system.compliance.industries import INDUSTRY_DIR, POLLUTANTS

PREFIX = "custom_"
VERIFIED = "operator_entered"
BASIS_OPTIONS = ["24-hour", "8-hour", "1-hour", "Daily", "Annual", "Other (see source)"]
COLUMNS = ["Process", "PM", "SO2", "NOx", "Averaging", "Source", "Notes"]


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")
    return s or "item"


def _read(path: Path) -> dict:
    return yaml.safe_load(open(path, encoding="utf-8")) or {}


def _write(path: Path, cfg: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)


def to_number(v):
    """Convert a table cell to a float, or None if blank or not a number."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _clean_rows(rows: list) -> tuple:
    """Validate table rows. Returns (clean rows, list of error messages)."""
    clean, errors, seen = [], [], set()
    for i, r in enumerate(rows, start=1):
        name = str(r.get("Process") or "").strip()
        limits = {p: to_number(r.get(p)) for p in POLLUTANTS}
        source = str(r.get("Source") or "").strip()
        basis = str(r.get("Averaging") or "").strip() or BASIS_OPTIONS[0]
        notes = str(r.get("Notes") or "").strip()

        if not name and all(v is None for v in limits.values()) and not source:
            continue  # empty row
        if not name:
            errors.append(f"Row {i}: enter the process name.")
            continue
        if not any(v is not None for v in limits.values()):
            errors.append(f"Row {i} ({name}): enter at least one limit (PM, SO2 or NOx).")
        for p, v in limits.items():
            if v is not None and v <= 0:
                errors.append(f"Row {i} ({name}): {p} must be greater than zero.")
        if not source:
            errors.append(f"Row {i} ({name}): enter the source of the limits (consent or notification).")

        key = slugify(name)
        if key in seen:
            errors.append(f"Process '{name}' appears more than once in the table.")
        seen.add(key)
        clean.append({"key": key, "name": name, "limits": limits,
                      "basis": basis, "source": source, "notes": notes})
    return clean, errors


def _store(procs: dict, clean: list, entered_by: str) -> None:
    stamp = f"{entered_by or 'operator'} on {datetime.now():%d %b %Y %H:%M}"
    for c in clean:
        procs[c["key"]] = {
            "label": c["name"],
            "limits": c["limits"],
            "averaging": c["basis"],
            "source": c["source"],
            "notes": c["notes"],
            "verified": VERIFIED,
            "last_edited": stamp,
        }


def save_processes(industry_name: str, entered_by: str, rows: list) -> tuple:
    """Add processes to an industry. Creates the industry file if it does not exist."""
    industry_name = str(industry_name or "").strip()
    if not industry_name:
        raise ValueError("Enter the industry or factory name.")

    clean, errors = _clean_rows(rows)
    if not clean and not errors:
        raise ValueError("No processes to save. Add at least one row.")

    path = INDUSTRY_DIR / f"{PREFIX}{slugify(industry_name)}.yaml"
    cfg = _read(path) if path.exists() else {}
    if not cfg:
        cfg = {
            "industry": f"{industry_name} (operator-defined)",
            "status": "operator_defined",
            "standard_source": "Operator-entered limits. The source is stated for each process.",
            "processes": {},
        }
    procs = cfg.setdefault("processes", {})
    for c in clean:
        if c["key"] in procs:
            errors.append(f"Process '{c['name']}' already exists for this industry. "
                          "Use Edit an existing industry to change it.")
    if errors:
        raise ValueError("\n".join(errors))

    _store(procs, clean, entered_by)
    _write(path, cfg)
    return path, len(clean)


def list_industry_files() -> dict:
    """{file stem: industry label} for operator-defined industries only."""
    out = {}
    for path in sorted(INDUSTRY_DIR.glob(f"{PREFIX}*.yaml")):
        cfg = _read(path)
        out[path.stem] = cfg.get("industry", path.stem)
    return out


def load_industry_rows(stem: str) -> list:
    """Rows for the editor, one per process in the industry file."""
    cfg = _read(INDUSTRY_DIR / f"{stem}.yaml")
    rows = []
    for key, pv in (cfg.get("processes") or {}).items():
        pv = pv or {}
        lim = pv.get("limits") or {}
        rows.append({
            "Process": pv.get("label", key),
            "PM": lim.get("PM"),
            "SO2": lim.get("SO2"),
            "NOx": lim.get("NOx"),
            "Averaging": pv.get("averaging", BASIS_OPTIONS[0]),
            "Source": pv.get("source", pv.get("notes", "")),
            "Notes": "" if "source" not in pv else pv.get("notes", ""),
        })
    return rows


def replace_industry(stem: str, rows: list, entered_by: str) -> int:
    """Replace all processes of one operator-defined industry with the edited table."""
    if not stem.startswith(PREFIX):
        raise ValueError("Only operator-defined industries can be edited here.")
    path = INDUSTRY_DIR / f"{stem}.yaml"
    if not path.exists():
        raise ValueError("This industry file no longer exists.")

    clean, errors = _clean_rows(rows)
    if errors:
        raise ValueError("\n".join(errors))
    if not clean:
        raise ValueError("An industry needs at least one process. Use Delete this industry to remove it.")

    cfg = _read(path)
    procs = {}
    _store(procs, clean, entered_by)
    cfg["processes"] = procs
    _write(path, cfg)
    return len(clean)


def delete_industry(stem: str) -> None:
    """Delete an operator-defined industry file. Built-in files are never touched."""
    if not stem.startswith(PREFIX):
        raise ValueError("Only operator-defined industries can be deleted here.")
    (INDUSTRY_DIR / f"{stem}.yaml").unlink(missing_ok=True)


def list_entries() -> list:
    """Flat list of all operator-defined processes, for the overview table."""
    rows = []
    for stem, label in list_industry_files().items():
        for r in load_industry_rows(stem):
            rows.append({
                "Industry": label,
                "Process": r["Process"],
                "PM": r["PM"],
                "SO2": r["SO2"],
                "NOx": r["NOx"],
                "Averaging": r["Averaging"],
                "Source": r["Source"],
                "Notes": r["Notes"],
            })
    return rows