import hashlib
import json
import sqlite3

import pandas as pd

IST = "Asia/Kolkata"
POLLUTANTS = ["PM", "SO2", "NOx"]
NAMES = {"PM": "PM (dust)", "SO2": "SO2", "NOx": "NOx"}
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2:latest"
TOP_N = 5


def load_frame(db_path: str) -> pd.DataFrame:
    """All stored 15-minute averages with IST year, month, key (YYYYMM) and day."""
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql("SELECT ts, pollutant, value FROM avg_15min", conn)
    except Exception:
        df = pd.DataFrame(columns=["ts", "pollutant", "value"])
    finally:
        conn.close()
    cols = ["local", "year", "month", "key", "day", "pollutant", "value"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    local = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(IST)
    return pd.DataFrame({
        "local": local.values,
        "year": local.dt.year.values,
        "month": local.dt.month.values,
        "key": (local.dt.year * 100 + local.dt.month).values,
        "day": local.dt.strftime("%Y-%m-%d").values,
        "pollutant": df["pollutant"].values,
        "value": df["value"].values,
    })


def month_label(key: int) -> str:
    return pd.Timestamp(year=key // 100, month=key % 100, day=1).strftime("%b %Y")


def pct_change(new, old):
    if new is None or old in (None, 0):
        return None
    return round((new - old) / old * 100, 1)


def stats(d: pd.DataFrame, limit) -> dict:
    """Mean, min, peak and contravention counts for the rows in d."""
    idx = d["value"].idxmax()
    n = int(len(d))
    over = int((d["value"] > limit).sum()) if limit is not None else None
    return {
        "mean": round(float(d["value"].mean()), 2),
        "min": round(float(d["value"].min()), 2),
        "max": round(float(d["value"].max()), 2),
        "max_time": d.loc[idx, "local"].strftime("%d %b %Y %H:%M"),
        "intervals": n,
        "limit": None if limit is None else float(limit),
        "over": over,
        "over_pct": None if over is None else round(over / n * 100, 2),
    }


def group_stats(d: pd.DataFrame, limit, by: str) -> list:
    rows = []
    for k, g in d.groupby(by):
        s = stats(g, limit)
        s["key"] = k if isinstance(k, str) else int(k)
        rows.append(s)
    return rows


def _with_change(rows: list) -> list:
    for i, r in enumerate(rows):
        r["change_pct"] = pct_change(r["mean"], rows[i - 1]["mean"]) if i > 0 else None
    return rows


def build_facts(df: pd.DataFrame, start_key: int, end_key: int, limits: dict) -> dict:
    d = df[(df["key"] >= start_key) & (df["key"] <= end_key)]
    single_month = start_key == end_key
    period = (month_label(start_key) if single_month
              else f"{month_label(start_key)} to {month_label(end_key)}")
    out = {
        "period": period,
        "single_month": single_month,
        "years": sorted({int(k) // 100 for k in d["key"].unique()}),
        "pollutants": {},
    }
    for p in POLLUTANTS:
        s = d[d["pollutant"] == p]
        if s.empty:
            continue
        lim = limits.get(p)
        yearly = _with_change(group_stats(s, lim, "year"))
        for y in yearly:
            y["label"] = str(y["key"])
        monthly = _with_change(group_stats(s, lim, "key"))
        for m in monthly:
            m["label"] = month_label(m["key"])
        daily = group_stats(s, lim, "day")
        top_days = sorted(daily, key=lambda x: x["max"], reverse=True)[:TOP_N]

        most_month = max(monthly, key=lambda m: m["mean"]) if len(monthly) > 1 else None
        most_day = max(daily, key=lambda x: x["mean"]) if single_month else None

        out["pollutants"][p] = {
            "overall": stats(s, lim),
            "yearly": yearly,
            "monthly": monthly,
            "daily": daily,
            "top_days": top_days,
            "most_polluted_month": most_month,
            "most_polluted_day": most_day,
        }
    return out


def _chg(p) -> str:
    if p is None:
        return "no comparable previous period"
    if p > 0:
        return f"a rise of {p:.1f}%"
    if p < 0:
        return f"a fall of {abs(p):.1f}%"
    return "no change"


def _cont(o) -> str:
    if o["over"] is None:
        return "no limit set"
    return f"{o['over']} of {o['intervals']} intervals above the limit ({o['over_pct']}%)"


def rule_narrative(f: dict) -> str:
    """Report text built only from the computed numbers."""
    lines = [f"Stack emission report: {f['period']}.", ""]
    for p, v in f["pollutants"].items():
        o = v["overall"]
        lines.append(NAMES[p])
        lines.append(
            f"- Average {o['mean']} mg/Nm³ over {o['intervals']} 15-minute intervals. "
            f"Highest reading {o['max']} mg/Nm³ on {o['max_time']}."
        )
        lines.append(f"- Contraventions: {_cont(o)}.")
        if len(v["yearly"]) > 1:
            for y in v["yearly"]:
                lines.append(
                    f"- {y['label']}: average {y['mean']} mg/Nm³, "
                    f"{_chg(y['change_pct'])} against the previous year, "
                    f"{'no limit' if y['over'] is None else str(y['over']) + ' contravention intervals'}."
                )
        if v["most_polluted_month"]:
            m = v["most_polluted_month"]
            lines.append(
                f"- Most polluted month: {m['label']}, average {m['mean']} mg/Nm³, "
                f"peak {m['max']} mg/Nm³."
            )
        if v["most_polluted_day"]:
            d = v["most_polluted_day"]
            lines.append(
                f"- Most polluted date: {d['key']}, average {d['mean']} mg/Nm³, "
                f"peak {d['max']} mg/Nm³ at {d['max_time']}."
            )
        if v["top_days"]:
            peaks = "; ".join(f"{t['max_time']} ({t['max']})" for t in v["top_days"][:3])
            lines.append(f"- Highest daily peaks: {peaks}.")
        lines.append("")
    return "\n".join(lines)


PROMPT = (
    "You are writing one section of a stack emission monitoring report for a foundry. "
    "Use only the numbers in the JSON below. Do not invent any number, cause or event. "
    "For each pollutant cover: average, rise or fall between years or months, contravention "
    "intervals, the most polluted month or date, and the highest peaks. End with a one-paragraph "
    "overall performance statement. Formal English, under 350 words.\n\nJSON:\n"
)


def ai_narrative(f: dict) -> tuple[str, str]:
    """Return (text, mode). Uses local Ollama if it is running, otherwise rule-based text."""
    import requests

    fallback = rule_narrative(f)
    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": PROMPT + json.dumps(f, default=str),
                "stream": False,
                "options": {"temperature": 0.2},
            },
            timeout=180,
        )
        resp.raise_for_status()
        text = resp.json()["response"].strip()
        return text, f"local AI ({OLLAMA_MODEL}). Review every number before use"
    except Exception as exc:
        return fallback, f"rule-based (local AI unavailable: {exc})"


def text_key(text: str) -> str:
    return "rep_box_" + hashlib.md5(text.encode("utf-8")).hexdigest()[:8]