import yaml

CONFIG_PATH = "config/scope3_factors.yaml"
SEP = " | "
DIRECT_UNIT = "tCO2e"  # activity already reported in tCO2e, so no factor is applied


def load_scope3(path: str = CONFIG_PATH) -> dict:
    """Return {category number: category config} from the YAML file."""
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    return cfg.get("categories") or {}


def activity_options(cats: dict) -> list[tuple[str, str, dict]]:
    """Flat list of (category name, activity key, activity config), in category order."""
    out = []
    for num in sorted(cats, key=int):
        c = cats[num]
        for key, act in (c.get("activities") or {}).items():
            out.append((c["name"], key, act))
    return out


def make_label(category_name: str, key: str) -> str:
    """The stored category value, e.g. '4. Upstream transportation and distribution | road_freight'."""
    return f"{category_name}{SEP}{key}"


def activity_name(key: str) -> str:
    return key.replace("_", " ").capitalize()


def tco2e(quantity: float, unit: str, act: dict | None, basis: str = "approved") -> float | None:
    """Emissions for one entry. Only the 'approved' basis is calculated; 'indicative' returns None.
    None if the activity is unknown, the unit does not match, or the factor is not set."""
    if act is None or unit != act["unit"]:
        return None
    if act["unit"] == DIRECT_UNIT:
        return round(quantity, 2)
    if basis != "approved":
        return None
    factor = act.get("factor")
    if factor is None:
        return None
    return round(quantity * factor, 2)


def has_approved(act: dict | None) -> bool:
    """True if this activity can produce a tCO2e figure."""
    if act is None:
        return False
    return act["unit"] == DIRECT_UNIT or act.get("factor") is not None