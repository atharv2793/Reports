from calendar import month_abbr

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import yaml

from system.compliance.industries import get_selection, load_industries
from system.compliance.evaluator import load_limits
from system.report.pdf import build_report_pdf
from system.report.report_facts import (
    NAMES, POLLUTANTS, build_facts, load_frame, rule_narrative, text_key,
)

CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
UNIT = "mg/Nm³"

GREEN = "#2ca02c"
RED = "#d62728"
NAVY = "#2f5d5a"
BLUE = "#1f77b4"
GREY = "#7f7f7f"
PALETTE = ["#9db9b6", "#ff7f0e", "#1f77b4", "#2ca02c", "#9467bd", "#8c564b", "#e377c2"]

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#444444",
    "axes.grid": True,
    "grid.color": "#dddddd",
    "grid.linewidth": 0.8,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.frameon": False,
    "legend.fontsize": 8,
    "font.family": "DejaVu Sans",
})


@st.cache_data(ttl=60)
def frame():
    return load_frame(CFG["database"]["path"])


def colour_for(v, lim) -> str:
    if lim is None:
        return GREY
    return RED if v > lim else GREEN


def draw_limit(ax, limit):
    if limit is not None:
        ax.axhline(limit, color=RED, linestyle="--", linewidth=1.6,
                   label=f"Limit {limit} {UNIT}", zorder=3)


def label_bars(ax, bars, texts):
    for bar, t in zip(bars, texts):
        if t is None:
            continue
        ax.annotate(t, (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7, color="#333333")


def fig_daily(v, p):
    lim = v["overall"]["limit"]
    daily = pd.DataFrame(v["daily"]).sort_values("key")
    x = mdates.date2num(pd.to_datetime(daily["key"]))
    colors = [colour_for(m, lim) for m in daily["max"]]

    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.bar(x, daily["max"], width=0.8, color=colors, alpha=0.9, label="Daily maximum", zorder=2)
    ax.plot(x, daily["mean"], color=NAVY, marker="o", markersize=2.5,
            linewidth=1.2, label="Daily average", zorder=4)
    avg = v["overall"]["mean"]
    ax.axhline(avg, color=BLUE, linestyle=":", linewidth=1.3,
               label=f"Period average {avg} {UNIT}", zorder=3)
    draw_limit(ax, lim)

    top = daily.loc[daily["max"].idxmax()]
    ax.annotate(
        f"Peak {top['max']} at {top['max_time']}",
        xy=(mdates.date2num(pd.to_datetime(top["key"])), top["max"]),
        xytext=(12, 12), textcoords="offset points", fontsize=8,
        arrowprops=dict(arrowstyle="->", color="#555555", lw=0.8),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#cccccc"),
    )
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(mdates.AutoDateLocator()))
    ax.set_title(f"{NAMES[p]}: daily maximum and average of 15-minute values")
    ax.set_ylabel(f"{NAMES[p]} ({UNIT})")
    ax.legend(loc="upper left", ncol=4)
    fig.tight_layout()
    return fig


def fig_monthly(v, p):
    lim = v["overall"]["limit"]
    m = pd.DataFrame(v["monthly"])
    colors = [colour_for(x, lim) for x in m["mean"]]

    fig, ax = plt.subplots(figsize=(11, 4.4))
    bars = ax.bar(m["label"], m["mean"], color=colors, width=0.65, label="Monthly average", zorder=2)
    label_bars(ax, bars, [f"{x:.1f}" for x in m["mean"]])
    draw_limit(ax, lim)

    mp = v["most_polluted_month"]
    title = f"{NAMES[p]}: monthly average"
    if mp:
        title += f" (most polluted: {mp['label']})"
    ax.set_title(title)
    ax.set_ylabel(f"{NAMES[p]} ({UNIT})")
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right")
    ax.legend(loc="upper right")
    fig.tight_layout()
    return fig


def fig_year_by_month(v, p):
    lim = v["overall"]["limit"]
    m = pd.DataFrame(v["monthly"])
    m["year"] = m["key"] // 100
    m["mon"] = m["key"] % 100
    years = sorted(m["year"].unique())
    width = 0.8 / len(years)

    fig, ax = plt.subplots(figsize=(11, 4.4))
    for i, y in enumerate(years):
        s = m[m["year"] == y]
        ax.bar(s["mon"] - 0.4 + width * (i + 0.5), s["mean"], width=width,
               color=PALETTE[i % len(PALETTE)], label=str(y), zorder=2)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels([month_abbr[i] for i in range(1, 13)])
    draw_limit(ax, lim)
    ax.set_title(f"{NAMES[p]}: monthly average, year by year")
    ax.set_ylabel(f"{NAMES[p]} ({UNIT})")
    ax.legend(loc="upper right", ncol=min(len(years), 6))
    fig.tight_layout()
    return fig


def fig_yearly(v, p):
    lim = v["overall"]["limit"]
    y = pd.DataFrame(v["yearly"])
    colors = [colour_for(x, lim) for x in y["mean"]]

    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    bars = ax.bar(y["label"], y["mean"], color=colors, width=0.55, zorder=2)
    texts = []
    for x, c in zip(y["mean"], y["change_pct"]):
        t = f"{x:.1f}"
        if c is not None and not pd.isna(c):
            t += f"\n{c:+.1f}%"
        texts.append(t)
    label_bars(ax, bars, texts)
    draw_limit(ax, lim)
    ax.set_title(f"{NAMES[p]}: yearly average (change against previous year)")
    ax.set_ylabel(f"{NAMES[p]} ({UNIT})")
    ax.legend(loc="upper right")
    fig.tight_layout()
    return fig


def fig_contravention(v, p):
    m = pd.DataFrame(v["monthly"])
    fig, ax = plt.subplots(figsize=(11, 3.8))
    bars = ax.bar(m["label"], m["over"], color=RED, width=0.65,
                  label="Intervals above limit", zorder=2)
    label_bars(ax, bars, [str(int(x)) for x in m["over"]])
    ax.set_title(f"{NAMES[p]}: intervals above limit per month")
    ax.set_ylabel("Intervals")
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right")
    ax.legend(loc="upper right")
    fig.tight_layout()
    return fig


def render_report():
    df = frame()
    if df.empty:
        st.info("No data yet. Run `python -m simulator.generate_history` first.")
        return

    # Industry and process names for the report title and caption
    industries = load_industries()
    ind_key, proc_key = get_selection(industries)
    if ind_key is None or proc_key is None:
        st.info("No industry or process is selected.")
        return
    ind_label = industries[ind_key]["label"]
    proc_label = industries[ind_key]["processes"][proc_key]["label"]
    limits = load_limits()

    # Stack report covers only the pollutants that have a limit for the selected process
    active = [p for p in POLLUTANTS if limits.get(p) is not None]
    if not active:
        st.info(f"{ind_label} - {proc_label} has no stack limits, so no report is produced.")
        return

    keys = sorted(int(k) for k in df["key"].unique())
    years = sorted({k // 100 for k in keys})
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    cur_key = now.year * 100 + now.month
    default_end = cur_key if cur_key in keys else keys[-1]
    first_this_year = next((k for k in keys if k // 100 == now.year), keys[0])
    default_start = first_this_year if first_this_year <= default_end else keys[0]

    st.subheader("Select the period")
    c1, c2, c3, c4 = st.columns(4)
    sy = c1.selectbox("From year", years, index=years.index(default_start // 100), key="rep_sy")
    sm = c2.selectbox("From month", list(range(1, 13)), index=default_start % 100 - 1,
                      format_func=lambda m: month_abbr[m], key="rep_sm")
    ey = c3.selectbox("To year", years, index=years.index(default_end // 100), key="rep_ey")
    em = c4.selectbox("To month", list(range(1, 13)), index=default_end % 100 - 1,
                      format_func=lambda m: month_abbr[m], key="rep_em")

    start_key, end_key = sy * 100 + sm, ey * 100 + em
    if start_key > end_key:
        st.warning("The start month must be the same as or before the end month.")
        return

    f = build_facts(df, start_key, end_key, limits)
    # Keep only pollutants with a limit
    f["pollutants"] = {p: v for p, v in f["pollutants"].items() if p in active}
    if not f["pollutants"]:
        st.info(f"No stack data for {f['period']}.")
        return

    multi_month = not f["single_month"]
    multi_year = len(f["years"]) > 1

    limit_text = ", ".join(f"{p} {limits[p]}" for p in active)
    st.header(f"Report: {f['period']}")
    st.caption(
        f"Industry: {ind_label}. Process: {proc_label}. Limits: {limit_text} {UNIT}. "
        "15-minute values, IST. Green: at or below the limit. Red: above the limit."
    )

    # Headline numbers: average coloured against the limit
    cols = st.columns(len(f["pollutants"]))
    for col, (p, v) in zip(cols, f["pollutants"].items()):
        o = v["overall"]
        lim = o["limit"]
        if o["mean"] > lim:
            colour, status = RED, f"above limit {lim}"
        else:
            colour, status = GREEN, f"within limit {lim}"
        col.markdown(
            f"**{NAMES[p]} average**  \n"
            f"<span style='color:{colour};font-size:2rem;font-weight:600'>"
            f"{o['mean']} {UNIT}</span>  \n"
            f"<span style='color:{colour}'>{status}</span>  \n"
            f"<small>peak {o['max']} at {o['max_time']}</small>",
            unsafe_allow_html=True,
        )
        col.metric("Intervals above limit", f"{o['over']} of {o['intervals']}",
                   f"{o['over_pct']}% of time", delta_color="off")

    # 1. Summary table
    st.header("1. Summary by pollutant")
    rows = []
    for p, v in f["pollutants"].items():
        o = v["overall"]
        rows.append({
            "Pollutant": NAMES[p],
            f"Average ({UNIT})": o["mean"],
            "Min": o["min"],
            "Max": o["max"],
            "Peak time": o["max_time"],
            "Limit": o["limit"],
            "Intervals above limit": o["over"],
            "Share above limit (%)": o["over_pct"],
        })
    summary = pd.DataFrame(rows)

    def colour_row(row):
        styles = [""] * len(row)
        lim = row["Limit"]
        for col in [f"Average ({UNIT})", "Max"]:
            idx = list(row.index).index(col)
            ok = row[col] <= lim
            styles[idx] = (f"color: {GREEN}; font-weight: 600" if ok
                           else f"color: {RED}; font-weight: 600")
        return styles

    st.dataframe(summary.style.apply(colour_row, axis=1),
                 use_container_width=True, hide_index=True)

    # 2. Year-wise
    if multi_year:
        st.header("2. Year-wise comparison")
        yr_rows = {}
        for p, v in f["pollutants"].items():
            for y in v["yearly"]:
                row = yr_rows.setdefault(y["label"], {"Year": y["label"]})
                row[f"{NAMES[p]} average"] = y["mean"]
                row[f"{NAMES[p]} change vs previous year (%)"] = y["change_pct"]
                row[f"{NAMES[p]} intervals above limit"] = y["over"]
        st.dataframe(pd.DataFrame(list(yr_rows.values())),
                     use_container_width=True, hide_index=True)

    # 3. Month-wise
    if multi_month:
        st.header("3. Month-wise comparison")
        mo_rows = {}
        for p, v in f["pollutants"].items():
            for m in v["monthly"]:
                row = mo_rows.setdefault(m["label"], {"Month": m["label"]})
                row[f"{NAMES[p]} average"] = m["mean"]
                row[f"{NAMES[p]} above limit"] = m["over"]
        st.dataframe(pd.DataFrame(list(mo_rows.values())),
                     use_container_width=True, hide_index=True)

    # 4. Graphs
    st.header("4. Graphs")
    figs = []
    tabs = st.tabs([NAMES[p] for p in f["pollutants"]])
    for tab, (p, v) in zip(tabs, f["pollutants"].items()):
        with tab:
            charts = [fig_daily(v, p)]
            if multi_month:
                charts.append(fig_monthly(v, p))
            if multi_year:
                charts.append(fig_year_by_month(v, p))
                charts.append(fig_yearly(v, p))
            if multi_month:
                charts.append(fig_contravention(v, p))
            for fig in charts:
                st.pyplot(fig)
            figs.extend(charts)

    # 5. High values
    st.header("5. Where the high values are")
    for p, v in f["pollutants"].items():
        st.subheader(NAMES[p])
        if f["single_month"] and v["most_polluted_day"]:
            mp = v["most_polluted_day"]
            st.write(f"Most polluted date: **{mp['key']}**, average {mp['mean']} {UNIT}, "
                     f"peak {mp['max']} {UNIT} at {mp['max_time']}.")
        elif v["most_polluted_month"]:
            mp = v["most_polluted_month"]
            st.write(f"Most polluted month: **{mp['label']}**, average {mp['mean']} {UNIT}, "
                     f"peak {mp['max']} {UNIT} at {mp['max_time']}.")
        lim = v["overall"]["limit"]
        peaks = pd.DataFrame([{
            "Date": t["key"],
            "Peak time": t["max_time"],
            f"Peak ({UNIT})": t["max"],
            f"Daily average ({UNIT})": t["mean"],
            "Above limit": "yes" if t["max"] > lim else "no",
        } for t in v["top_days"]])
        st.caption("Highest daily peaks")
        st.dataframe(peaks, use_container_width=True, hide_index=True)

    # 6. Report text and downloads
    st.header("6. Report text")
    st.caption("Generated from the numbers above. Review every line before sending.")

    if st.session_state.get("rep_period") != f["period"]:
        st.session_state.pop("rep_text", None)
        st.session_state["rep_period"] = f["period"]

    if st.button("Generate AI draft (local llama3.2)", key="rep_ai"):
        from system.report.report_facts import ai_narrative
        text, mode = ai_narrative(f)
        st.session_state["rep_text"] = text
        st.session_state["rep_mode"] = mode

    text = st.session_state.get("rep_text", rule_narrative(f))
    mode = st.session_state.get("rep_mode", "rule-based")
    st.caption(f"Source of text: {mode}")
    edited = st.text_area("Edit before saving", value=text, height=380, key=text_key(text))

    try:
        pdf_bytes = build_report_pdf(
            figs, edited,
            title=f"Stack Emission Report: {f['period']} ({ind_label} - {proc_label})",
        )
    finally:
        for fig in figs:
            plt.close(fig)

    slug = f"stack_report_{start_key}_{end_key}"
    d1, d2 = st.columns(2)
    d1.download_button("Download report (.txt)", data=edited,
                       file_name=f"{slug}.txt", mime="text/plain")
    d2.download_button("Download report (PDF)", data=pdf_bytes,
                       file_name=f"{slug}.pdf", mime="application/pdf")