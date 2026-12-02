# import sqlite3

# import pandas as pd
# import plotly.graph_objects as go
# import streamlit as st
# import yaml

# # utf-8 encoding is needed so µ and ³ in the YAML display correctly on Windows
# CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
# AMB_CFG = yaml.safe_load(open("config/ambient_limits.yaml", encoding="utf-8"))
# AMB_CAT = AMB_CFG["category"]
# AMB_SPEC = AMB_CFG["pollutants"]
# STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4", "Station 5"]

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
#         f"Limits: NAAQS 2009, Category {AMB_CAT}. Compliance is checked on 24-hour means "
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

#     # Compliance summary and daily charts
#     frames, rows = {}, []
#     for p, spec in AMB_SPEC.items():
#         limit = spec["limit"][AMB_CAT]
#         dm = ambient_daily(amb_sel, p, spec["basis"])
#         frames[p] = (dm, limit, spec)
#         for name, g in dm.groupby("station"):
#             over = int((g["value"] > limit).sum())
#             rows.append({
#                 "Station": name,
#                 "Pollutant": p,
#                 "Averaging": spec["basis"],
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
#                 key=f"amb_chart_{p}",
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

# utf-8 encoding is needed so µ and ³ in the YAML display correctly on Windows
CFG = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
AMB_CFG = yaml.safe_load(open("config/ambient_limits.yaml", encoding="utf-8"))
DEFAULT_CAT = AMB_CFG["category"]
AMB_SPEC = AMB_CFG["pollutants"]
STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4", "Station 5"]

CATEGORY_LABELS = {
    "A": "Category A (ecologically sensitive areas)",
    "B": "Category B (industrial, residential, rural and other areas)",
}

STATION_COLORS = {
    "Station 1": "#1f77b4",
    "Station 2": "#ff7f0e",
    "Station 3": "#2ca02c",
    "Station 4": "#9467bd",
    "Station 5": "#8c564b",
}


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
        # Year and month in IST, matching the emission report
        local = a["ts"].dt.tz_convert("Asia/Kolkata")
        a["year"] = local.dt.year
        a["month_key"] = local.dt.strftime("%Y-%m")
    return a


def month_label(ym: str) -> str:
    return pd.Timestamp(ym + "-01").strftime("%b %Y")


def ambient_daily(a: pd.DataFrame, p: str, basis: str) -> pd.DataFrame:
    """Per station and IST day: 24-hour mean, or the daily maximum of rolling 8-hour means."""
    out = []
    sub = a[a["pollutant"] == p]
    for name, g in sub.groupby("station"):
        s = pd.Series(g["value"].values, index=g["ts"].dt.tz_convert("Asia/Kolkata")).sort_index()
        if basis == "8h":
            daily = s.rolling("8h", min_periods=24).mean().resample("D").max()
        else:
            daily = s.resample("D").mean()
        for day, v in daily.dropna().items():
            out.append({"station": name, "day": day.strftime("%Y-%m-%d"), "value": v})
    return pd.DataFrame(out)


def stats_table(df: pd.DataFrame) -> pd.DataFrame:
    """Min, Max and Avg of the 15-minute values per pollutant, with the unit."""
    out = {}
    for p in AMB_SPEC:
        d = df[df["pollutant"] == p]["value"]
        if d.empty:
            continue
        out[p] = {"Min": d.min(), "Max": d.max(), "Avg": d.mean()}
    t = pd.DataFrame(out).T.round(2)
    t.insert(0, "UoM", [AMB_SPEC[p]["unit"] for p in t.index])
    t.index.name = "Parameter"
    return t


def daily_chart(dm: pd.DataFrame, p: str, limit: float, spec: dict) -> go.Figure:
    fig = go.Figure()
    for name, g in dm.groupby("station"):
        color = STATION_COLORS.get(name, "#333333")
        fig.add_trace(go.Scatter(
            x=g["day"], y=g["value"],
            mode="lines+markers", name=name,
            line=dict(color=color, width=2),
            marker=dict(size=6, color=color),
            hovertemplate=f"{name}<br>%{{x}}<br>%{{y:.1f}} {spec['unit']}<extra></extra>",
        ))

    top = max(limit * 1.1, dm["value"].max() * 1.1)
    fig.add_hline(
        y=limit, line_dash="dash", line_color="red", line_width=2,
        annotation_text=f"NAAQS limit {limit} {spec['unit']}",
        annotation_position="top left",
    )
    fig.update_layout(
        height=480,
        margin=dict(l=10, r=10, t=60, b=110),
        title=dict(text=f"{p}: daily {spec['basis']} value per station", x=0, y=0.97),
        xaxis_title="Day (IST)",
        yaxis_title=f"{p} ({spec['unit']})",
        yaxis=dict(range=[0, top], gridcolor="rgba(128,128,128,0.2)"),
        xaxis=dict(showgrid=False),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="left", x=0, title_text=""),
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def render_ambient():
    """Draw the whole ambient section. Called by this file or by dashboard/app.py."""
    station = st.sidebar.selectbox(
        "Ambient station",
        ["All stations"] + STATIONS,
        index=0,
        key="amb_station",
    )

    # Category selector, directly below the station selector
    cats = ["A", "B"]
    cat = st.sidebar.selectbox(
        "Ambient category",
        cats,
        index=cats.index(DEFAULT_CAT),
        format_func=lambda c: CATEGORY_LABELS[c],
        key="amb_category",
    )

    amb = load_ambient()
    if amb.empty:
        st.info("No ambient data yet. Run `python -m simulator.generate_ambient` first.")
        return

    # Period controls: year, then start and end month
    years_avail = sorted(amb["year"].unique())
    c1, c2, c3 = st.columns(3)
    sel_year = c1.selectbox("Year", ["All years"] + list(years_avail), index=0, key="amb_year")

    scope = amb if sel_year == "All years" else amb[amb["year"] == sel_year]
    month_opts = sorted(scope["month_key"].unique())

    start_m = c2.selectbox(
        "Start month", month_opts, index=0,
        format_func=month_label, key=f"amb_start_{sel_year}",
    )
    end_m = c3.selectbox(
        "End month", month_opts, index=len(month_opts) - 1,
        format_func=month_label, key=f"amb_end_{sel_year}",
    )

    if start_m > end_m:
        st.warning("Start month must be the same as or before the end month.")
        return

    period = scope[(scope["month_key"] >= start_m) & (scope["month_key"] <= end_m)]
    if period.empty:
        st.info("No ambient data for this range.")
        return

    sel = sorted(period["station"].unique()) if station == "All stations" else [station]
    amb_sel = period[period["station"].isin(sel)]

    first = period["ts"].dt.tz_convert("Asia/Kolkata").min()
    last = period["ts"].dt.tz_convert("Asia/Kolkata").max()
    st.caption(
        f"Range: {month_label(start_m)} to {month_label(end_m)} "
        f"({first:%d %b %Y} to {last:%d %b %Y}, IST). "
        f"Limits: NAAQS 2009, Category {cat}. Compliance is checked on 24-hour means "
        "(daily maximum of 8-hour means for O₃ and CO)."
    )

    # Min, max and average
    st.header("Min, max and average by station")

    if station == "All stations":
        st.subheader("All stations")
        parts = []
        for s in sel:
            t = stats_table(period[period["station"] == s]).drop(columns="UoM")
            t.columns = [f"{s} {c}" for c in t.columns]
            parts.append(t)
        wide = pd.concat(parts, axis=1)
        wide.insert(0, "UoM", [AMB_SPEC[p]["unit"] for p in wide.index])
        wide.index.name = "Parameter"
        st.dataframe(wide.reset_index(), use_container_width=True, hide_index=True)

    for s in sel:
        st.subheader(s)
        t = stats_table(period[period["station"] == s])
        if t.empty:
            st.info(f"No data for {s} in this range.")
        else:
            st.dataframe(t.reset_index(), use_container_width=True, hide_index=True)

    # Compliance summary and daily charts, using the selected category
    frames, rows = {}, []
    for p, spec in AMB_SPEC.items():
        limit = spec["limit"][cat]
        dm = ambient_daily(amb_sel, p, spec["basis"])
        frames[p] = (dm, limit, spec)
        for name, g in dm.groupby("station"):
            over = int((g["value"] > limit).sum())
            rows.append({
                "Station": name,
                "Pollutant": p,
                "Averaging": spec["basis"],
                "Category": cat,
                "Limit": limit,
                "Unit": spec["unit"],
                "Highest": round(g["value"].max(), 2),
                "Mean": round(g["value"].mean(), 2),
                "Days": len(g),
                "Days over limit": over,
                "Status": "Exceeds" if over > 0 else "Within",
            })

    st.header("Compliance against NAAQS")
    if rows:
        st.subheader("Compliance summary")
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No ambient data for the selected station.")

    st.subheader("Daily values against NAAQS limit")
    tabs = st.tabs(list(AMB_SPEC.keys()))
    for tab, p in zip(tabs, AMB_SPEC.keys()):
        with tab:
            dm, limit, spec = frames[p]
            if dm.empty:
                st.info(f"No {p} data for the selected station and range.")
                continue
            st.plotly_chart(
                daily_chart(dm, p, limit, spec),
                use_container_width=True,
                key=f"amb_chart_{p}_{cat}",
            )


# Runs only when this file is started on its own
if __name__ == "__main__":
    st.set_page_config(page_title="Ambient Air Monitoring", layout="wide")
    st.title("Ambient Air Monitoring")
    render_ambient()