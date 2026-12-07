# import sqlite3

# import pandas as pd
# import plotly.graph_objects as go
# import streamlit as st
# import yaml

# # utf-8 encoding is needed so µ and ³ in the YAML display correctly on Windows
# CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
# AMB_CFG = yaml.safe_load(open("config/ambient_limits.yaml", encoding="utf-8"))
# DEFAULT_CAT = AMB_CFG["category"]
# AMB_SPEC = AMB_CFG["pollutants"]
# STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4", "Station 5"]

# CATEGORY_LABELS = {
#     "A": "Category A (ecologically sensitive areas)",
#     "B": "Category B (industrial, residential, rural and other areas)",
# }

# STATION_COLORS = {
#     "Station 1": "#1f77b4",
#     "Station 2": "#ff7f0e",
#     "Station 3": "#2ca02c",
#     "Station 4": "#9467bd",
#     "Station 5": "#8c564b",
# }


# @st.cache_data(ttl=30)
# def load_ambient() -> pd.DataFrame:
#     conn = sqlite3.connect(CFG["database"]["path"])
#     try:
#         a = pd.read_sql("SELECT ts, station, pollutant, value FROM ambient_15min", conn)
#     except Exception:
#         a = pd.DataFrame()
#     finally:
#         conn.close()
#     if not a.empty:
#         a["ts"] = pd.to_datetime(a["ts"], utc=True)
#         # Year and month in IST, matching the emission report
#         local = a["ts"].dt.tz_convert("Asia/Kolkata")
#         a["year"] = local.dt.year
#         a["month_key"] = local.dt.strftime("%Y-%m")
#     return a


# def month_label(ym: str) -> str:
#     return pd.Timestamp(ym + "-01").strftime("%b %Y")


# def ambient_daily(a: pd.DataFrame, p: str, basis: str) -> pd.DataFrame:
#     """Per station and IST day: 24-hour mean, or the daily maximum of rolling 8-hour means."""
#     out = []
#     sub = a[a["pollutant"] == p]
#     for name, g in sub.groupby("station"):
#         s = pd.Series(g["value"].values, index=g["ts"].dt.tz_convert("Asia/Kolkata")).sort_index()
#         if basis == "8h":
#             daily = s.rolling("8h", min_periods=24).mean().resample("D").max()
#         else:
#             daily = s.resample("D").mean()
#         for day, v in daily.dropna().items():
#             out.append({"station": name, "day": day.strftime("%Y-%m-%d"), "value": v})
#     return pd.DataFrame(out)


# def stats_table(df: pd.DataFrame) -> pd.DataFrame:
#     """Min, Max and Avg of the 15-minute values per pollutant, with the unit."""
#     out = {}
#     for p in AMB_SPEC:
#         d = df[df["pollutant"] == p]["value"]
#         if d.empty:
#             continue
#         out[p] = {"Min": d.min(), "Max": d.max(), "Avg": d.mean()}
#     t = pd.DataFrame(out).T.round(2)
#     t.insert(0, "UoM", [AMB_SPEC[p]["unit"] for p in t.index])
#     t.index.name = "Parameter"
#     return t


# def daily_chart(dm: pd.DataFrame, p: str, limit: float, spec: dict) -> go.Figure:
#     fig = go.Figure()
#     for name, g in dm.groupby("station"):
#         color = STATION_COLORS.get(name, "#333333")
#         fig.add_trace(go.Scatter(
#             x=g["day"], y=g["value"],
#             mode="lines+markers", name=name,
#             line=dict(color=color, width=2),
#             marker=dict(size=6, color=color),
#             hovertemplate=f"{name}<br>%{{x}}<br>%{{y:.1f}} {spec['unit']}<extra></extra>",
#         ))

#     top = max(limit * 1.1, dm["value"].max() * 1.1)
#     fig.add_hline(
#         y=limit, line_dash="dash", line_color="red", line_width=2,
#         annotation_text=f"NAAQS limit {limit} {spec['unit']}",
#         annotation_position="top left",
#     )
#     fig.update_layout(
#         height=480,
#         margin=dict(l=10, r=10, t=60, b=110),
#         title=dict(text=f"{p}: daily {spec['basis']} value per station", x=0, y=0.97),
#         xaxis_title="Day (IST)",
#         yaxis_title=f"{p} ({spec['unit']})",
#         yaxis=dict(range=[0, top], gridcolor="rgba(128,128,128,0.2)"),
#         xaxis=dict(showgrid=False),
#         hovermode="x unified",
#         legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="left", x=0, title_text=""),
#         plot_bgcolor="rgba(0,0,0,0)",
#     )
#     return fig


# def render_ambient():
#     """Draw the whole ambient section. Called by this file or by dashboard/app.py."""
#     station = st.sidebar.selectbox(
#         "Ambient station",
#         ["All stations"] + STATIONS,
#         index=0,
#         key="amb_station",
#     )

#     # Category selector, directly below the station selector
#     cats = ["A", "B"]
#     cat = st.sidebar.selectbox(
#         "Ambient category",
#         cats,
#         index=cats.index(DEFAULT_CAT),
#         format_func=lambda c: CATEGORY_LABELS[c],
#         key="amb_category",
#     )

#     amb = load_ambient()
#     if amb.empty:
#         st.info("No ambient data yet. Run `python -m simulator.generate_ambient` first.")
#         return

#     # Period controls: year, then start and end month
#     years_avail = sorted(amb["year"].unique())
#     c1, c2, c3 = st.columns(3)
#     sel_year = c1.selectbox("Year", ["All years"] + list(years_avail), index=0, key="amb_year")

#     scope = amb if sel_year == "All years" else amb[amb["year"] == sel_year]
#     month_opts = sorted(scope["month_key"].unique())

#     start_m = c2.selectbox(
#         "Start month", month_opts, index=0,
#         format_func=month_label, key=f"amb_start_{sel_year}",
#     )
#     end_m = c3.selectbox(
#         "End month", month_opts, index=len(month_opts) - 1,
#         format_func=month_label, key=f"amb_end_{sel_year}",
#     )

#     if start_m > end_m:
#         st.warning("Start month must be the same as or before the end month.")
#         return

#     period = scope[(scope["month_key"] >= start_m) & (scope["month_key"] <= end_m)]
#     if period.empty:
#         st.info("No ambient data for this range.")
#         return

#     sel = sorted(period["station"].unique()) if station == "All stations" else [station]
#     amb_sel = period[period["station"].isin(sel)]

#     first = period["ts"].dt.tz_convert("Asia/Kolkata").min()
#     last = period["ts"].dt.tz_convert("Asia/Kolkata").max()
#     st.caption(
#         f"Range: {month_label(start_m)} to {month_label(end_m)} "
#         f"({first:%d %b %Y} to {last:%d %b %Y}, IST). "
#         f"Limits: NAAQS 2009, Category {cat}. Compliance is checked on 24-hour means "
#         "(daily maximum of 8-hour means for O₃ and CO)."
#     )

#     # Min, max and average
#     st.header("Min, max and average by station")

#     if station == "All stations":
#         st.subheader("All stations")
#         parts = []
#         for s in sel:
#             t = stats_table(period[period["station"] == s]).drop(columns="UoM")
#             t.columns = [f"{s} {c}" for c in t.columns]
#             parts.append(t)
#         wide = pd.concat(parts, axis=1)
#         wide.insert(0, "UoM", [AMB_SPEC[p]["unit"] for p in wide.index])
#         wide.index.name = "Parameter"
#         st.dataframe(wide.reset_index(), use_container_width=True, hide_index=True)

#     for s in sel:
#         st.subheader(s)
#         t = stats_table(period[period["station"] == s])
#         if t.empty:
#             st.info(f"No data for {s} in this range.")
#         else:
#             st.dataframe(t.reset_index(), use_container_width=True, hide_index=True)

#     # Compliance summary and daily charts, using the selected category
#     frames, rows = {}, []
#     for p, spec in AMB_SPEC.items():
#         limit = spec["limit"][cat]
#         dm = ambient_daily(amb_sel, p, spec["basis"])
#         frames[p] = (dm, limit, spec)
#         for name, g in dm.groupby("station"):
#             over = int((g["value"] > limit).sum())
#             rows.append({
#                 "Station": name,
#                 "Pollutant": p,
#                 "Averaging": spec["basis"],
#                 "Category": cat,
#                 "Limit": limit,
#                 "Unit": spec["unit"],
#                 "Highest": round(g["value"].max(), 2),
#                 "Mean": round(g["value"].mean(), 2),
#                 "Days": len(g),
#                 "Days over limit": over,
#                 "Status": "Exceeds" if over > 0 else "Within",
#             })

#     st.header("Compliance against NAAQS")
#     if rows:
#         st.subheader("Compliance summary")
#         st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
#     else:
#         st.info("No ambient data for the selected station.")

#     st.subheader("Daily values against NAAQS limit")
#     tabs = st.tabs(list(AMB_SPEC.keys()))
#     for tab, p in zip(tabs, AMB_SPEC.keys()):
#         with tab:
#             dm, limit, spec = frames[p]
#             if dm.empty:
#                 st.info(f"No {p} data for the selected station and range.")
#                 continue
#             st.plotly_chart(
#                 daily_chart(dm, p, limit, spec),
#                 use_container_width=True,
#                 key=f"amb_chart_{p}_{cat}",
#             )


# # Runs only when this file is started on its own
# if __name__ == "__main__":
#     st.set_page_config(page_title="Ambient Air Monitoring", layout="wide")
#     st.title("Ambient Air Monitoring")
#     render_ambient()

import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml

IST = "Asia/Kolkata"
CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
AMB_CFG = yaml.safe_load(open("config/ambient_limits.yaml", encoding="utf-8"))
DEFAULT_CAT = AMB_CFG["category"]
AMB_SPEC = AMB_CFG["pollutants"]

CATEGORY_LABELS = {
    "A": "Category A (ecologically sensitive areas)",
    "B": "Category B (industrial, residential, rural and other areas)",
}
BASIS_LABEL = {
    "24h": "24-hour mean",
    "8h": "8-hour maximum",
    "1h": "1-hour maximum",
    "annual": "annual mean",
}
PALETTE = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b",
           "#e377c2", "#7f7f7f", "#bcbd22", "#17becf", "#d62728"]


def station_names(n: int) -> list:
    return [f"Station {i}" for i in range(1, n + 1)]


def station_color(name: str) -> str:
    try:
        idx = int(name.split()[-1]) - 1
    except ValueError:
        idx = 0
    return PALETTE[idx % len(PALETTE)]


@st.cache_data(ttl=30)
def load_ambient() -> pd.DataFrame:
    conn = sqlite3.connect(CFG["database"]["path"])
    try:
        a = pd.read_sql("SELECT ts, station, pollutant, value FROM ambient_15min", conn)
    except Exception:
        a = pd.DataFrame()
    finally:
        conn.close()
    if not a.empty:
        a["ts"] = pd.to_datetime(a["ts"], utc=True)
        local = a["ts"].dt.tz_convert(IST)
        a["year"] = local.dt.year
        a["month_key"] = local.dt.strftime("%Y-%m")
    return a


def month_label(ym: str) -> str:
    return pd.Timestamp(ym + "-01").strftime("%b %Y")


def daily_values(a: pd.DataFrame, p: str, basis: str) -> pd.DataFrame:
    """Per station and IST day for a short-term standard.
    24h: daily mean. 8h: daily maximum of rolling 8-hour means. 1h: daily maximum of hourly means."""
    out = []
    sub = a[a["pollutant"] == p]
    for name, g in sub.groupby("station"):
        s = pd.Series(g["value"].values, index=g["ts"].dt.tz_convert(IST)).sort_index()
        if basis == "8h":
            d = s.rolling("8h", min_periods=24).mean().resample("D").max()
        elif basis == "1h":
            d = s.resample("1h").mean().resample("D").max()
        else:
            d = s.resample("D").mean()
        for day, v in d.dropna().items():
            out.append({"station": name, "day": day.strftime("%Y-%m-%d"), "value": float(v)})
    return pd.DataFrame(out)


def annual_values(a: pd.DataFrame, p: str) -> pd.DataFrame:
    """Per station mean over the selected period, for annual standards."""
    sub = a[a["pollutant"] == p]
    if sub.empty:
        return pd.DataFrame(columns=["station", "value", "n"])
    g = sub.groupby("station")["value"]
    return pd.DataFrame({"station": g.mean().index, "value": g.mean().values, "n": g.size().values})


def stats_table(df: pd.DataFrame, pols: list) -> pd.DataFrame:
    out = {}
    for p in pols:
        d = df[df["pollutant"] == p]["value"]
        if d.empty:
            continue
        out[p] = {"Min": d.min(), "Max": d.max(), "Avg": d.mean()}
    if not out:
        return pd.DataFrame()
    t = pd.DataFrame(out).T.round(2)
    t.insert(0, "UoM", [AMB_SPEC[p]["unit"] for p in t.index])
    t.index.name = "Parameter"
    return t


def daily_chart(dm: pd.DataFrame, p: str, basis: str, limit: float, unit: str) -> go.Figure:
    fig = go.Figure()
    for name, g in dm.groupby("station"):
        color = station_color(name)
        fig.add_trace(go.Scatter(
            x=g["day"], y=g["value"], mode="lines+markers", name=name,
            line=dict(color=color, width=2), marker=dict(size=6, color=color),
            hovertemplate=f"{name}<br>%{{x}}<br>%{{y:.2f}} {unit}<extra></extra>",
        ))
    top = max(limit * 1.1, dm["value"].max() * 1.1)
    fig.add_hline(y=limit, line_dash="dash", line_color="red", line_width=2,
                  annotation_text=f"NAAQS limit {limit} {unit}", annotation_position="top left")
    fig.update_layout(
        height=460,
        margin=dict(l=10, r=10, t=60, b=110),
        title=dict(text=f"{p}: daily {BASIS_LABEL[basis]} per station", x=0, y=0.97),
        xaxis_title="Day (IST)",
        yaxis_title=f"{p} ({unit})",
        yaxis=dict(range=[0, top], gridcolor="rgba(128,128,128,0.2)"),
        xaxis=dict(showgrid=False),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="left", x=0, title_text=""),
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def annual_chart(av: pd.DataFrame, p: str, limit: float, unit: str) -> go.Figure:
    colors = [station_color(s) for s in av["station"]]
    fig = go.Figure(go.Bar(
        x=av["station"], y=av["value"], marker_color=colors,
        text=[f"{v:.2f}" for v in av["value"]], textposition="outside",
    ))
    fig.add_hline(y=limit, line_dash="dash", line_color="red", line_width=2,
                  annotation_text=f"NAAQS annual limit {limit} {unit}", annotation_position="top left")
    top = max(limit * 1.2, av["value"].max() * 1.2) if not av.empty else limit * 1.2
    fig.update_layout(
        height=420, margin=dict(l=10, r=10, t=60, b=10),
        title=dict(text=f"{p}: annual mean over the selected period", x=0, y=0.97),
        yaxis_title=f"{p} ({unit})", yaxis=dict(range=[0, top]),
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def render_ambient():
    # ---------------------------------------------------------------- sidebar controls
    st.sidebar.header("Ambient setup")
    n_stations = int(st.sidebar.number_input(
        "Number of stations", min_value=1, max_value=50, value=5, step=1, key="amb_n"))
    STATIONS = station_names(n_stations)

    cats = ["A", "B"]
    cat = st.sidebar.selectbox(
        "Ambient category", cats, index=cats.index(DEFAULT_CAT),
        format_func=lambda c: CATEGORY_LABELS[c], key="amb_category")

    st.sidebar.markdown("**Pollutants to analyse**")
    selected = []
    for p, spec in AMB_SPEC.items():
        basis_txt = ", ".join(
            f"{BASIS_LABEL[s['basis']]} {s['limit'][cat]} {spec['unit']}" for s in spec["standards"])
        if st.sidebar.checkbox(f"{p}  ({basis_txt})", value=True, key=f"amb_pol_{p}_{cat}"):
            selected.append(p)

    station_choice = st.sidebar.selectbox(
        "Station", ["All stations"] + STATIONS, index=0, key=f"amb_station_{n_stations}")

    # ---------------------------------------------------------------- data
    amb = load_ambient()
    if amb.empty:
        st.info("No ambient data yet. Run `python -m simulator.generate_ambient` first.")
        return

    with st.expander("NAAQS 2009 limits (CPCB Gazette, 18 November 2009)"):
        ref_rows = []
        for p, spec in AMB_SPEC.items():
            for s in spec["standards"]:
                ref_rows.append({
                    "Pollutant": p,
                    "Averaging": BASIS_LABEL[s["basis"]],
                    "Category A (sensitive)": s["limit"]["A"],
                    "Category B (industrial/residential)": s["limit"]["B"],
                    "Unit": spec["unit"],
                })
        st.dataframe(pd.DataFrame(ref_rows), use_container_width=True, hide_index=True)

    if not selected:
        st.info("Select at least one pollutant in the sidebar.")
        return

    have = set(amb["pollutant"].unique())
    no_data = [p for p in selected if p not in have]
    if no_data:
        st.caption(f"No data in the database for: {', '.join(no_data)}. These are shown as no data.")
    pols = [p for p in selected if p in have]

    stations_in_data = set(amb["station"].unique())
    sel = [s for s in STATIONS if s in stations_in_data] if station_choice == "All stations" else [station_choice]
    missing = [s for s in STATIONS if s not in stations_in_data]
    if missing:
        st.caption(f"No data in the database for: {', '.join(missing)}.")

    years_avail = sorted(amb["year"].unique())
    c1, c2, c3 = st.columns(3)
    sel_year = c1.selectbox("Year", ["All years"] + list(years_avail), index=0, key="amb_year")
    scope = amb if sel_year == "All years" else amb[amb["year"] == sel_year]
    month_opts = sorted(scope["month_key"].unique())
    start_m = c2.selectbox("Start month", month_opts, index=0,
                           format_func=month_label, key=f"amb_start_{sel_year}")
    end_m = c3.selectbox("End month", month_opts, index=len(month_opts) - 1,
                         format_func=month_label, key=f"amb_end_{sel_year}")

    if start_m > end_m:
        st.warning("Start month must be the same as or before the end month.")
        return

    period = scope[(scope["month_key"] >= start_m) & (scope["month_key"] <= end_m)]
    if period.empty:
        st.info("No ambient data for this range.")
        return

    amb_sel = period[period["station"].isin(sel) & period["pollutant"].isin(pols)]
    first = period["ts"].dt.tz_convert(IST).min()
    last = period["ts"].dt.tz_convert(IST).max()
    st.caption(
        f"Range: {month_label(start_m)} to {month_label(end_m)} "
        f"({first:%d %b %Y} to {last:%d %b %Y}, IST). Limits: NAAQS 2009, Category {cat}. "
        "Short-term standards are checked on daily values. Annual standards are checked on the period mean."
    )

    if amb_sel.empty:
        st.info("No data for the selected pollutants and stations in this range.")
        return

    # ---------------------------------------------------------------- min, max, average
    st.header("Min, max and average by station")
    if station_choice == "All stations" and len(sel) > 1:
        st.subheader("All stations")
        parts = []
        for s in sel:
            t = stats_table(period[(period["station"] == s) & period["pollutant"].isin(pols)], pols)
            if t.empty:
                continue
            t = t.drop(columns="UoM")
            t.columns = [f"{s} {c}" for c in t.columns]
            parts.append(t)
        if parts:
            wide = pd.concat(parts, axis=1)
            wide.insert(0, "UoM", [AMB_SPEC[p]["unit"] for p in wide.index])
            wide.index.name = "Parameter"
            st.dataframe(wide.reset_index(), use_container_width=True, hide_index=True)

    for s in sel:
        st.subheader(s)
        t = stats_table(period[(period["station"] == s) & period["pollutant"].isin(pols)], pols)
        if t.empty:
            st.info(f"No data for {s} in this range.")
        else:
            st.dataframe(t.reset_index(), use_container_width=True, hide_index=True)

    # ---------------------------------------------------------------- compliance: one row per standard
    standards = []
    for p in pols:
        spec = AMB_SPEC[p]
        for s in spec["standards"]:
            standards.append((p, spec["unit"], s["basis"], s["limit"][cat]))

    rows, results = [], {}
    for p, unit, basis, limit in standards:
        if basis == "annual":
            av = annual_values(amb_sel, p)
            results[(p, basis)] = ("annual", av, limit, unit)
            for _, r in av.iterrows():
                rows.append({
                    "Station": r["station"], "Pollutant": p, "Standard": BASIS_LABEL[basis],
                    "Category": cat, "Limit": limit, "Unit": unit,
                    "Value": round(r["value"], 2), "Days over limit": "n/a",
                    "Status": "Exceeds" if r["value"] > limit else "Within",
                })
        else:
            dm = daily_values(amb_sel, p, basis)
            results[(p, basis)] = ("daily", dm, limit, unit)
            for name, g in dm.groupby("station"):
                over = int((g["value"] > limit).sum())
                rows.append({
                    "Station": name, "Pollutant": p, "Standard": BASIS_LABEL[basis],
                    "Category": cat, "Limit": limit, "Unit": unit,
                    "Value": round(g["value"].max(), 2), "Days over limit": over,
                    "Status": "Exceeds" if over > 0 else "Within",
                })

    st.header("Compliance against NAAQS")
    if rows:
        st.subheader("Compliance summary")
        st.caption(
            "Value is the highest daily value for short-term standards, and the period mean for annual standards. "
            "NAAQS allows 2% of short-term values above the limit, but not on two consecutive days. "
            "'Exceeds' here means at least one day (or the mean) is above the limit."
        )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No values for the selected pollutants and stations.")

    # ---------------------------------------------------------------- charts: one tab per standard
    if results:
        st.subheader("Values against NAAQS limits")
        labels = [f"{p} {BASIS_LABEL[b]}" for (p, b) in results.keys()]
        tabs = st.tabs(labels)
        for tab, ((p, basis), (kind, data, limit, unit)) in zip(tabs, results.items()):
            with tab:
                if data is None or len(data) == 0:
                    st.info(f"No {p} data for the selected stations and range.")
                    continue
                if kind == "annual":
                    st.plotly_chart(annual_chart(data, p, limit, unit),
                                    use_container_width=True,
                                    key=f"amb_annual_{p}_{basis}_{cat}_{n_stations}")
                else:
                    st.plotly_chart(daily_chart(data, p, basis, limit, unit),
                                    use_container_width=True,
                                    key=f"amb_chart_{p}_{basis}_{cat}_{n_stations}")


# Runs only when this file is started on its own
if __name__ == "__main__":
    st.set_page_config(page_title="Ambient Air Monitoring", layout="wide")
    st.title("Ambient Air Monitoring")
    render_ambient()