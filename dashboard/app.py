# import sqlite3

# import pandas as pd
# import plotly.graph_objects as go
# import streamlit as st
# import yaml

# from dashboard.ambient_app import render_ambient

# from system.compliance.evaluator import (
#     evaluate,
#     get_selected_furnace,
#     load_all_furnaces,
#     set_selected_furnace,
# )
# from system.compliance.industries import get_selection, load_industries, set_selection


# cfg = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
# POLLUTANTS = ["PM", "SO2", "NOx"]
# TABLE = "avg_15min"
# FURNACES = load_all_furnaces()
# LABELS = {
#     "induction_furnace": "Induction furnace",
#     "electric_arc_furnace": "Electric arc furnace",
#     "cupola_below_3_mt_hr": "Cupola, below 3 MT/hr",
#     "cupola_3_mt_hr_and_above": "Cupola, 3 MT/hr and above",
#     "re_heating_sensitive_area": "Re-heating, sensitive area",
#     "re_heating_other_area": "Re-heating, other area",
# }

# st.set_page_config(page_title="Foundry CEMS", layout="wide")
# st.sidebar.subheader("Emission Reports")
# # View switch: only the selected view's controls and content are shown
# view = st.sidebar.radio(
#     "View",
#     ["Stack emissions", "Ambient air", "Green House Gas"],
#     key="view",
# )

# if view == "Monthly report":
#     from dashboard.report_app import render_report

#     st.title("Stack Emission Report")
#     render_report()
#     st.stop()
# if view == "Green House Gas":
#     from dashboard.ghg_app import render_ghg

#     st.title("Green House Gas Emissions")
#     render_ghg()
#     st.stop()  # furnace, month and stack controls are skipped in this view

# if view == "Ambient air":
#     st.title("Ambient Air Monitoring (NAAQS 2009)")
#     render_ambient()
#     st.stop()  # nothing below this line runs in the ambient view
# if st.session_state.get("show_report", False):
#     from dashboard.report_app import render_report

#     if st.button("← Back to stack emissions", key="back_to_stack"):
#         st.session_state["show_report"] = False
#         st.rerun()

#     st.title("Stack Emission Report")
#     render_report()
#     st.stop()  # stack, furnace and month controls are skipped while the report is open

# st.title("Stack Emission Monitoring Report: PM, SO₂, NOx")

# # # Sidebar furnace selector
# # st.sidebar.header("Furnace")
# # names = list(FURNACES.keys())
# # current = get_selected_furnace()
# # choice = st.sidebar.selectbox(
# #     "Furnace type",
# #     names,
# #     index=names.index(current),
# #     format_func=lambda n: LABELS.get(n, n),
# # )
# # if choice != current:
# #     set_selected_furnace(choice)
# #     st.rerun()

# # LIMITS = FURNACES[choice]



# INDUSTRIES = load_industries()
# cur_ind, cur_proc = get_selection(INDUSTRIES)
# ind_keys = list(INDUSTRIES.keys())

# st.sidebar.header("Industry")
# industry = st.sidebar.selectbox(
#     "Industry",
#     ind_keys,
#     index=ind_keys.index(cur_ind),
#     format_func=lambda k: INDUSTRIES[k]["label"],
#     key="sb_industry",
# )
# PROCS = INDUSTRIES[industry]["processes"]
# proc_keys = list(PROCS.keys())

# if proc_keys:
#     proc_index = proc_keys.index(cur_proc) if (industry == cur_ind and cur_proc in proc_keys) else 0
#     choice = st.sidebar.selectbox(
#         "Process",
#         proc_keys,
#         index=proc_index,
#         format_func=lambda k: PROCS[k]["label"],
#         key="sb_process",
#     )
# else:
#     choice = None
#     st.sidebar.warning("No process limits are defined for this industry yet.")

# if choice is not None and (industry, choice) != (cur_ind, cur_proc):
#     set_selection(industry, choice)
#     st.rerun()

# if choice is None:
#     FURNACES, LABELS = {}, {}
#     LIMITS = {"PM": None, "SO2": None, "NOx": None}
#     st.warning(
#         f"{INDUSTRIES[industry]['label']} has no emission limits defined yet. "
#         "Readings are shown without a limit. Add its process file in config/industries/."
#     )
# else:
#     FURNACES = {k: v["limits"] for k, v in PROCS.items()}
#     LABELS = {k: v["label"] for k, v in PROCS.items()}
#     LIMITS = FURNACES[choice]
#     if PROCS[choice]["verified"] != "visual":
#         st.sidebar.caption(
#             "These limits are not yet visually verified against the source. Check before reporting."
#         )
#     # Only pollutants with a defined limit are analysed and shown
#     ACTIVE = [p for p in POLLUTANTS if LIMITS.get(p) is not None]

#     if INDUSTRIES[industry]["source"]:
#         st.sidebar.caption(f"Source: {INDUSTRIES[industry]['source']}")












# @st.cache_data(ttl=30)
# def load_data() -> pd.DataFrame:
#     conn = sqlite3.connect(cfg["database"]["path"])
#     try:
#         df = pd.read_sql(f"SELECT ts, pollutant, value FROM {TABLE}", conn)
#     except Exception:
#         df = pd.DataFrame()
#     finally:
#         conn.close()
#     if not df.empty:
#         df["ts"] = pd.to_datetime(df["ts"], utc=True)
#         df = df.sort_values("ts")
#     return df


# def daily_summary(d: pd.DataFrame, limit) -> pd.DataFrame:
#     """One row per day, with status recomputed from the selected furnace's limit."""
#     if d.empty:
#         return pd.DataFrame()
#     d = d.assign(
#         day=d["ts"].dt.strftime("%Y-%m-%d"),
#         status=[evaluate(v, limit) for v in d["value"]],
#     )
#     out = (
#         d.groupby("day")
#         .agg(
#             max_value=("value", "max"),
#             mean_value=("value", "mean"),
#             intervals=("value", "count"),
#             contraventions=("status", lambda s: int((s == "CONTRAVENTION").sum())),
#             warnings=("status", lambda s: int((s == "WARNING").sum())),
#         )
#         .reset_index()
#     )
#     out["max_value"] = out["max_value"].round(1)
#     out["mean_value"] = out["mean_value"].round(1)
#     return out


# def bar_chart(summary: pd.DataFrame, pollutant: str, limit) -> go.Figure:
#     colors = [
#         "#d62728" if (limit is not None and v > limit) else "#1f77b4"
#         for v in summary["max_value"]
#     ]
#     fig = go.Figure(go.Bar(x=summary["day"], y=summary["max_value"], marker_color=colors,
#                            name="Daily max"))
#     if limit is not None:
#         fig.add_hline(y=limit, line_dash="dash", line_color="red",
#                       annotation_text=f"Limit {limit} mg/Nm³")
#     fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10),
#                       xaxis_title="Day", yaxis_title=f"{pollutant} (mg/Nm³)",
#                       title="Highest 15-minute average per day")
#     return fig


# def contravention_chart(summary: pd.DataFrame) -> go.Figure:
#     fig = go.Figure(go.Bar(x=summary["day"], y=summary["contraventions"],
#                            marker_color="#d62728", name="Contraventions"))
#     fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10),
#                       xaxis_title="Day", yaxis_title="Intervals over limit",
#                       title="Contravention intervals per day")
#     return fig


# df = load_data()
# if df.empty:
#     st.warning("No data yet. Run `python -m simulator.generate_history` first.")
#     st.stop()

# months = sorted(df["ts"].dt.strftime("%Y-%m").unique())
# month_labels = {m: pd.Timestamp(m + "-01").strftime("%b %Y") for m in months}

# choice_month = st.sidebar.selectbox(
#     "Month",
#     ["All months"] + months,
#     index=len(months),  # defaults to the latest month
#     format_func=lambda m: "All months" if m == "All months" else month_labels[m],
# )

# if choice_month == "All months":
#     period_label = "All months"
# else:
#     df = df[df["ts"].dt.strftime("%Y-%m") == choice_month]
#     period_label = month_labels[choice_month]


# daily = {p: daily_summary(df[df["pollutant"] == p], LIMITS.get(p)) for p in POLLUTANTS}

# if ACTIVE:
#     limit_text = ", ".join(f"{p} {LIMITS[p]}" for p in ACTIVE)
#     st.caption(f"Limits in use: {LABELS.get(choice, choice)} - {limit_text} mg/Nm³")
# else:
#     st.info(
#         "No stack limits are defined for this process yet, so no compliance analytics are shown. "
#         "Add the limits in config/industries/ or choose another process."
#     )

# st.button(
#     "Open stack emission report",
#     key="open_stack_report",
#     on_click=lambda: st.session_state.update(show_report=True),
# )

# tabs = st.tabs(ACTIVE) if ACTIVE else []
# for tab, p in zip(tabs, ACTIVE):
#     with tab:
#         summary = daily[p]
#         limit = LIMITS.get(p)
#         if summary.empty:
#             st.info("No data in this range.")
#             continue
#         if limit is None:
#             st.info(f"No {p} limit is defined for this furnace type.")

#         c1, c2, c3 = st.columns(3)
#         c1.metric("Days shown", len(summary))
#         c2.metric("Contravention intervals", int(summary["contraventions"].sum()))
#         c3.metric("Highest 15-min average", f"{summary['max_value'].max():.1f} mg/Nm³")

#         st.plotly_chart(bar_chart(summary, p, limit), use_container_width=True, key=f"bar_{p}")
#         st.plotly_chart(contravention_chart(summary), use_container_width=True, key=f"contra_{p}")

#         st.subheader("Daily summary")
#         st.dataframe(summary, use_container_width=True, hide_index=True)


# st.divider()
# st.subheader("Average emissions for selected period")

# start_day = df["ts"].min().strftime("%Y-%m-%d") if not df.empty else "-"
# end_day = df["ts"].max().strftime("%Y-%m-%d") if not df.empty else "-"
# st.caption(f"Period: {start_day} to {end_day} ({period_label})")

# monthly_cols = st.columns(len(ACTIVE)) if ACTIVE else []
# for col, p in zip(monthly_cols, ACTIVE):
#     d = df[df["pollutant"] == p]
#     limit = LIMITS.get(p)
#     if d.empty:
#         col.info(f"No {p} data in this period.")
#         continue
#     avg = d["value"].mean()
#     if limit is None:
#         col.metric(f"{p} average", f"{avg:.1f} mg/Nm³", "no limit set")
#     else:
#         above = avg > limit
#         col.metric(
#             f"{p} average",
#             f"{avg:.1f} mg/Nm³",
#             f"{'Above' if above else 'Within'} limit ({limit} mg/Nm³)",
#             delta_color="inverse" if above else "normal",
#         )

# summary_table = pd.DataFrame([
#     {
#         "Pollutant": p,
#         "Average (mg/Nm³)": round(df[df["pollutant"] == p]["value"].mean(), 1),
#         "Limit (mg/Nm³)": LIMITS.get(p),
#     }
#     for p in ACTIVE if not df[df["pollutant"] == p].empty
# ])
# st.dataframe(summary_table, use_container_width=True, hide_index=True)


# st.divider()
# st.header("Emission monitoring report")

# full = load_data()
# if full.empty:
#     st.info("No data yet. Run `python -m simulator.generate_history` first.")
# else:
#     full = full.assign(local_ts=full["ts"].dt.tz_convert("Asia/Kolkata"))
#     full = full.assign(
#         year=full["local_ts"].dt.year,
#         month_key=full["local_ts"].dt.strftime("%Y-%m"),
#     )
#     POLL_LABEL = {"PM": "PM (SPM)", "SO2": "SO₂", "NOx": "NOx"}

#     def month_label(ym: str) -> str:
#         return pd.Timestamp(ym + "-01").strftime("%b %Y")

#     years_avail = sorted(full["year"].unique())
#     c1, c2, c3 = st.columns(3)
#     sel_year = c1.selectbox("Year", ["All years"] + list(years_avail), index=0, key="rep_year")

#     scope = full if sel_year == "All years" else full[full["year"] == sel_year]
#     month_opts = sorted(scope["month_key"].unique())

#     # Keys include the year so the month widgets reset when the year changes
#     start_m = c2.selectbox(
#         "Start month", month_opts, index=0,
#         format_func=month_label, key=f"rep_start_{sel_year}",
#     )
#     end_m = c3.selectbox(
#         "End month", month_opts, index=len(month_opts) - 1,
#         format_func=month_label, key=f"rep_end_{sel_year}",
#     )

#     if start_m > end_m:
#         st.warning("Start month must be the same as or before the end month.")
#     else:
#         period = scope[(scope["month_key"] >= start_m) & (scope["month_key"] <= end_m)]

#         first = period["local_ts"].min().strftime("%d %b %Y")
#         last = period["local_ts"].max().strftime("%d %b %Y")
#         st.caption(
#             f"Range: {month_label(start_m)} to {month_label(end_m)} "
#             f"({first} to {last}, IST). Limits: {LABELS.get(choice, choice)} (mg/Nm³)."
#         )

#         # Table 1: average against the selected furnace limits for the range
#         st.subheader("Period average against prescribed limits")
#         rows = []
#         for p in POLLUTANTS:
#             d = period[period["pollutant"] == p]
#             if d.empty:
#                 continue
#             limit = LIMITS.get(p)
#             avg = d["value"].mean()
#             rows.append({
#                 "Pollutant": POLL_LABEL[p],
#                 "Prescribed limit": "none" if limit is None else str(limit),
#                 "Result (average)": round(avg, 2),
#                 "Highest 15-min": round(d["value"].max(), 2),
#                 "Status": "No limit" if limit is None
#                           else ("Above limit" if avg > limit else "Within limit"),
#             })
#         if rows:
#             st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
#         else:
#             st.info("No data for this range.")

#         # Table 2: monthly averages for each month in the range
#         st.subheader("Monthly average (mg/Nm³)")
#         if period.empty:
#             st.info("No data for this range.")
#         else:
#             piv = (
#                 period.pivot_table(index="pollutant", columns="month_key", values="value", aggfunc="mean")
#                 .reindex(POLLUTANTS)
#                 .dropna(how="all")
#             )
#             piv.columns = [pd.Timestamp(c + "-01").strftime("%b'%y") for c in piv.columns]
#             piv["Average"] = piv.mean(axis=1)
#             piv = piv.round(2)
#             piv.index = [POLL_LABEL[p] for p in piv.index]
#             piv.index.name = "Pollutant"
#             st.dataframe(piv.reset_index(), use_container_width=True, hide_index=True)


# st.divider()
# st.header("Air emissions (tonnes) by financial year")

# FLOW = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["stack"]["flue_gas_flow_nm3_per_hr"]
# INTERVAL_H = 0.25  # each stored value is a 15-minute average
# POLS_AIR = ["PM", "NOx", "SO2"]
# AIR_NAMES = {"PM": "Dust", "NOx": "NOx", "SO2": "SOx"}


# def with_tonnes(raw: pd.DataFrame) -> pd.DataFrame:
#     """Add local-time month/year, financial year label, and tonnes per 15-minute row."""
#     if raw.empty:
#         return raw
#     d = raw.copy()
#     local = d["ts"].dt.tz_convert("Asia/Kolkata")
#     d["month"] = local.dt.month
#     d["year"] = local.dt.year
#     d["ym"] = local.dt.strftime("%Y-%m")
#     d["fy_start"] = d["year"].where(d["month"] >= 4, d["year"] - 1)
#     d["fy_label"] = d["fy_start"].apply(lambda y: f"FY {y}-{(y + 1) % 100:02d}")
#     d["tonnes"] = d["value"] * FLOW * INTERVAL_H / 1e9
#     return d


# air = with_tonnes(load_data())
# if air.empty:
#     st.info("No data yet. Run `python -m simulator.generate_history` first.")
# else:
#     months_avail = sorted(air["ym"].unique())

#     def month_label(ym: str) -> str:
#         return pd.Timestamp(ym + "-01").strftime("%b %Y")

#     c1, c2 = st.columns(2)
#     start_m = c1.selectbox(
#         "Start month", months_avail, index=0,
#         format_func=month_label, key="air_start",
#     )
#     end_m = c2.selectbox(
#         "End month", months_avail, index=len(months_avail) - 1,
#         format_func=month_label, key="air_end",
#     )

#     if start_m > end_m:
#         st.warning("Start month must be the same as or before the end month.")
#     else:
#         rng = air[(air["ym"] >= start_m) & (air["ym"] <= end_m)]
#         fy_tot = rng.groupby(["pollutant", "fy_label"], as_index=False)["tonnes"].sum()

#         st.caption(
#             f"Range: {month_label(start_m)} to {month_label(end_m)} (IST). "
#             f"Tonnes use a flue gas flow of {FLOW:,} Nm³/hr (placeholder in config/settings.yaml). "
#             "Financial year runs April to March. A financial year with less than 12 months "
#             "in the selected range is partial."
#         )

#         # Totals across the whole selected range (all financial years in it)
#         cols = st.columns(len(POLS_AIR) + 1)
#         grand = 0.0
#         for col, p in zip(cols, POLS_AIR):
#             v = float(fy_tot.loc[fy_tot["pollutant"] == p, "tonnes"].sum())
#             grand += v
#             col.metric(f"{AIR_NAMES[p]} total", f"{v:,.2f} t")
#         cols[-1].metric("All pollutants", f"{grand:,.2f} t")
#         st.caption(
#             f"Totals for {month_label(start_m)} to {month_label(end_m)}, "
#             "summed across every financial year in that range."
#         )

#         for p in POLS_AIR:
#             d = fy_tot[fy_tot["pollutant"] == p].sort_values("fy_label", ascending=False)
#             if d.empty:
#                 continue
#             st.subheader(f"{AIR_NAMES[p]} - absolute emissions")
#             fig = go.Figure(go.Bar(
#                 x=d["tonnes"],
#                 y=d["fy_label"],
#                 orientation="h",
#                 marker_color="#2f5d5a",
#                 text=[f"{v:,.2f}" for v in d["tonnes"]],
#                 textposition="outside",
#                 cliponaxis=False,
#             ))
#             fig.update_layout(
#                 height=120 + 60 * len(d),
#                 margin=dict(l=10, r=80, t=10, b=10),
#                 xaxis_title="tonnes",
#                 yaxis=dict(autorange="reversed"),
#             )
#             st.plotly_chart(fig, use_container_width=True, key=f"air_{p}")


# st.divider()
# st.header("Year-on-year comparison (same month)")

# if air.empty:
#     st.info("No data yet.")
# else:
#     years = sorted(air["year"].unique())
#     c1, c2, c3 = st.columns(3)
#     month_num = c1.selectbox(
#         "Month",
#         list(range(1, 13)),
#         index=int(air["month"].max()) - 1,
#         format_func=lambda m: pd.Timestamp(2000, m, 1).strftime("%B"),
#     )
#     year_a = c2.selectbox("Base year", years, index=0)
#     year_b = c3.selectbox("Compare year", years, index=len(years) - 1)
#     mon = pd.Timestamp(2000, month_num, 1).strftime("%b")

#     if year_a == year_b:
#         st.warning("Pick two different years to compare.")
#     else:
#         sel = air[air["month"] == month_num]
#         tot = (
#             sel.groupby(["pollutant", "year"])["tonnes"].sum()
#             .unstack("year")
#             .reindex(index=POLS_AIR, columns=[year_a, year_b])
#             .fillna(0)
#         )
#         days = (
#             sel.assign(day=sel["ts"].dt.tz_convert("Asia/Kolkata").dt.date)
#             .groupby("year")["day"].nunique()
#             .reindex([year_a, year_b])
#             .fillna(0)
#             .astype(int)
#         )
#         st.caption(
#             f"{mon} {year_a}: {days[year_a]} days of data. "
#             f"{mon} {year_b}: {days[year_b]} days of data. "
#             "Compare totals only when both months are complete."
#         )

#         fig = go.Figure()
#         for y, color in [(year_a, "#9db9b6"), (year_b, "#2f5d5a")]:
#             vals = tot[y]
#             fig.add_trace(go.Bar(
#                 y=[AIR_NAMES[p] for p in POLS_AIR],
#                 x=list(vals),
#                 orientation="h",
#                 name=f"{mon} {y}",
#                 marker_color=color,
#                 text=[f"{v:,.2f}" for v in vals],
#                 textposition="outside",
#                 cliponaxis=False,
#             ))
#         fig.update_layout(
#             barmode="group",
#             height=460,
#             margin=dict(l=10, r=90, t=30, b=10),
#             xaxis_title="tonnes",
#             yaxis=dict(autorange="reversed"),
#             legend=dict(orientation="h", y=1.08),
#         )
#         st.plotly_chart(fig, use_container_width=True, key="yoy_chart")

#         base = tot[year_a].replace(0, float("nan"))
#         change = (tot[year_b] - tot[year_a]) / base * 100
#         table = pd.DataFrame({
#             "Pollutant": [AIR_NAMES[p] for p in POLS_AIR],
#             f"{mon} {year_a} (t)": tot[year_a].round(2).values,
#             f"{mon} {year_b} (t)": tot[year_b].round(2).values,
#             "Change (%)": change.round(1).values,
#         })
#         st.dataframe(table, use_container_width=True, hide_index=True)


import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml

from dashboard.ambient_app import render_ambient
from system.compliance.evaluator import evaluate, load_limits
from system.compliance.industries import get_selection, load_industries, set_selection

st.set_page_config(page_title="Reports", layout="wide")

cfg = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))
POLLUTANTS = ["PM", "SO2", "NOx"]
TABLE = "avg_15min"
POLL_LABEL = {"PM": "PM (SPM)", "SO2": "SO₂", "NOx": "NOx"}

# ---------------------------------------------------------------- sidebar: views
st.sidebar.subheader("Emission Reports")
view = st.sidebar.radio(
    "View",
    ["Stack emissions", "Ambient air", "Green House Gas","Manage limits"],
    key="view",
)

if view == "Green House Gas":
    from dashboard.ghg_app import render_ghg

    st.title("Green House Gas Emissions")
    render_ghg()
    st.stop()

if view == "Ambient air":
    st.title("Ambient Air Monitoring (NAAQS 2009)")
    render_ambient()
    st.stop()
    
if view == "Manage limits":
    from dashboard.limits_app import render_limits_manager

    st.title("Industry and process limits")
    render_limits_manager()
    st.stop()
if st.session_state.get("show_report", False):
    from dashboard.report_app import render_report

    if st.button("← Back to stack emissions", key="back_to_stack"):
        st.session_state["show_report"] = False
        st.rerun()

    st.title("Stack Emission Report")
    render_report()
    st.stop()

st.title("Stack Emission Monitoring Report")

# ---------------------------------------------------------------- sidebar: industry and process
INDUSTRIES = load_industries()
cur_ind, cur_proc = get_selection(INDUSTRIES)
ind_keys = list(INDUSTRIES.keys())

st.sidebar.header("Industry")
industry = st.sidebar.selectbox(
    "Industry",
    ind_keys,
    index=ind_keys.index(cur_ind),
    format_func=lambda k: INDUSTRIES[k]["label"],
    key="sb_industry",
)
PROCS = INDUSTRIES[industry]["processes"]
proc_keys = list(PROCS.keys())

if proc_keys:
    proc_index = proc_keys.index(cur_proc) if (industry == cur_ind and cur_proc in proc_keys) else 0
    choice = st.sidebar.selectbox(
        "Process",
        proc_keys,
        index=proc_index,
        format_func=lambda k: PROCS[k]["label"],
        key="sb_process",
    )
else:
    choice = None
    st.sidebar.warning("No process limits are defined for this industry yet.")

if choice is not None and (industry, choice) != (cur_ind, cur_proc):
    set_selection(industry, choice)
    st.rerun()

if choice is None:
    LIMITS = {"PM": None, "SO2": None, "NOx": None}
    LABELS = {}
    ACTIVE = []
    st.warning(
        f"{INDUSTRIES[industry]['label']} has no emission limits defined yet. "
        "Add its process file in config/industries/."
    )
else:
    LIMITS = PROCS[choice]["limits"]
    LABELS = {k: v["label"] for k, v in PROCS.items()}
    ACTIVE = [p for p in POLLUTANTS if LIMITS.get(p) is not None]
    if PROCS[choice]["verified"] != "visual":
        st.sidebar.caption(
            "These limits are not yet visually verified against the source. Check before reporting."
        )
    if INDUSTRIES[industry]["source"]:
        st.sidebar.caption(f"Source: {INDUSTRIES[industry]['source']}")

# ---------------------------------------------------------------- data
@st.cache_data(ttl=30)
def load_data() -> pd.DataFrame:
    conn = sqlite3.connect(cfg["database"]["path"])
    try:
        df = pd.read_sql(f"SELECT ts, pollutant, value FROM {TABLE}", conn)
    except Exception:
        df = pd.DataFrame()
    finally:
        conn.close()
    if not df.empty:
        df["ts"] = pd.to_datetime(df["ts"], utc=True)
        df = df.sort_values("ts")
    return df


def daily_summary(d: pd.DataFrame, limit) -> pd.DataFrame:
    """One row per day, with status recomputed from the selected process limit."""
    if d.empty:
        return pd.DataFrame()
    d = d.assign(
        day=d["ts"].dt.strftime("%Y-%m-%d"),
        status=[evaluate(v, limit) for v in d["value"]],
    )
    out = (
        d.groupby("day")
        .agg(
            max_value=("value", "max"),
            mean_value=("value", "mean"),
            intervals=("value", "count"),
            contraventions=("status", lambda s: int((s == "CONTRAVENTION").sum())),
            warnings=("status", lambda s: int((s == "WARNING").sum())),
        )
        .reset_index()
    )
    out["max_value"] = out["max_value"].round(1)
    out["mean_value"] = out["mean_value"].round(1)
    return out


def bar_chart(summary: pd.DataFrame, pollutant: str, limit) -> go.Figure:
    colors = [
        "#d62728" if (limit is not None and v > limit) else "#1f77b4"
        for v in summary["max_value"]
    ]
    fig = go.Figure(go.Bar(x=summary["day"], y=summary["max_value"], marker_color=colors,
                           name="Daily max"))
    if limit is not None:
        fig.add_hline(y=limit, line_dash="dash", line_color="red",
                      annotation_text=f"Limit {limit} mg/Nm³")
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Day", yaxis_title=f"{pollutant} (mg/Nm³)",
                      title="Highest 15-minute average per day")
    return fig


def contravention_chart(summary: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Bar(x=summary["day"], y=summary["contraventions"],
                           marker_color="#d62728", name="Contraventions"))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Day", yaxis_title="Intervals over limit",
                      title="Contravention intervals per day")
    return fig


df = load_data()
if df.empty:
    st.warning("No data yet. Run `python -m simulator.generate_history` first.")
    st.stop()

months = sorted(df["ts"].dt.strftime("%Y-%m").unique())
month_labels = {m: pd.Timestamp(m + "-01").strftime("%b %Y") for m in months}

choice_month = st.sidebar.selectbox(
    "Month",
    ["All months"] + months,
    index=len(months),  # defaults to the latest month
    format_func=lambda m: "All months" if m == "All months" else month_labels[m],
)

if choice_month == "All months":
    period_label = "All months"
else:
    df = df[df["ts"].dt.strftime("%Y-%m") == choice_month]
    period_label = month_labels[choice_month]

# ---------------------------------------------------------------- stack analytics (limited pollutants)
if ACTIVE:
    limit_text = ", ".join(f"{p} {LIMITS[p]}" for p in ACTIVE)
    st.caption(f"Limits in use: {LABELS.get(choice, choice)} - {limit_text} mg/Nm³")
else:
    st.info(
        "No stack limits are defined for this process yet, so no compliance analytics are shown. "
        "Add the limits in config/industries/ or choose another process."
    )

st.button(
    "Open stack emission report",
    key="open_stack_report",
    on_click=lambda: st.session_state.update(show_report=True),
)

daily = {p: daily_summary(df[df["pollutant"] == p], LIMITS.get(p)) for p in ACTIVE}

tabs = st.tabs(ACTIVE) if ACTIVE else []
for tab, p in zip(tabs, ACTIVE):
    with tab:
        summary = daily[p]
        limit = LIMITS.get(p)
        if summary.empty:
            st.info("No data in this range.")
            continue

        c1, c2, c3 = st.columns(3)
        c1.metric("Days shown", len(summary))
        c2.metric("Contravention intervals", int(summary["contraventions"].sum()))
        c3.metric("Highest 15-min average", f"{summary['max_value'].max():.1f} mg/Nm³")

        st.plotly_chart(bar_chart(summary, p, limit), use_container_width=True, key=f"bar_{p}")
        st.plotly_chart(contravention_chart(summary), use_container_width=True, key=f"contra_{p}")

        st.subheader("Daily summary")
        st.dataframe(summary, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- period averages
st.divider()
st.subheader("Average emissions for selected period")

if df.empty:
    st.info("No data for this period.")
else:
    start_day = df["ts"].min().strftime("%Y-%m-%d")
    end_day = df["ts"].max().strftime("%Y-%m-%d")
    st.caption(f"Period: {start_day} to {end_day} ({period_label})")

    if ACTIVE:
        monthly_cols = st.columns(len(ACTIVE))
        for col, p in zip(monthly_cols, ACTIVE):
            d = df[df["pollutant"] == p]
            limit = LIMITS.get(p)
            if d.empty:
                col.info(f"No {p} data in this period.")
                continue
            avg = d["value"].mean()
            if limit is None:
                col.metric(f"{p} average", f"{avg:.1f} mg/Nm³", "no limit set")
            else:
                above = avg > limit
                col.metric(
                    f"{p} average",
                    f"{avg:.1f} mg/Nm³",
                    f"{'Above' if above else 'Within'} limit ({limit} mg/Nm³)",
                    delta_color="inverse" if above else "normal",
                )

        summary_table = pd.DataFrame([
            {
                "Pollutant": p,
                "Average (mg/Nm³)": round(df[df["pollutant"] == p]["value"].mean(), 1),
                "Limit (mg/Nm³)": LIMITS.get(p),
            }
            for p in ACTIVE if not df[df["pollutant"] == p].empty
        ])
        st.dataframe(summary_table, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- emission monitoring report (tables)
st.divider()
st.header("Emission monitoring report")

full = load_data()
if full.empty:
    st.info("No data yet. Run `python -m simulator.generate_history` first.")
elif not ACTIVE:
    st.info("No limits defined for this process, so the period report is not shown.")
else:
    full = full.assign(local_ts=full["ts"].dt.tz_convert("Asia/Kolkata"))
    full = full.assign(
        year=full["local_ts"].dt.year,
        month_key=full["local_ts"].dt.strftime("%Y-%m"),
    )

    def month_label(ym: str) -> str:
        return pd.Timestamp(ym + "-01").strftime("%b %Y")

    years_avail = sorted(full["year"].unique())
    c1, c2, c3 = st.columns(3)
    sel_year = c1.selectbox("Year", ["All years"] + list(years_avail), index=0, key="rep_year")

    scope = full if sel_year == "All years" else full[full["year"] == sel_year]
    month_opts = sorted(scope["month_key"].unique())

    start_m = c2.selectbox(
        "Start month", month_opts, index=0,
        format_func=month_label, key=f"rep_start_{sel_year}",
    )
    end_m = c3.selectbox(
        "End month", month_opts, index=len(month_opts) - 1,
        format_func=month_label, key=f"rep_end_{sel_year}",
    )

    if start_m > end_m:
        st.warning("Start month must be the same as or before the end month.")
    else:
        period = scope[(scope["month_key"] >= start_m) & (scope["month_key"] <= end_m)]

        first = period["local_ts"].min().strftime("%d %b %Y")
        last = period["local_ts"].max().strftime("%d %b %Y")
        st.caption(
            f"Range: {month_label(start_m)} to {month_label(end_m)} "
            f"({first} to {last}, IST). Limits: {LABELS.get(choice, choice)} (mg/Nm³)."
        )

        st.subheader("Period average against prescribed limits")
        rows = []
        for p in ACTIVE:
            d = period[period["pollutant"] == p]
            if d.empty:
                continue
            limit = LIMITS.get(p)
            avg = d["value"].mean()
            rows.append({
                "Pollutant": POLL_LABEL[p],
                "Prescribed limit": limit,
                "Result (average)": round(avg, 2),
                "Highest 15-min": round(d["value"].max(), 2),
                "Status": "Above limit" if avg > limit else "Within limit",
            })
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No data for this range.")

        st.subheader("Monthly average (mg/Nm³)")
        if period.empty:
            st.info("No data for this range.")
        else:
            piv = (
                period.pivot_table(index="pollutant", columns="month_key", values="value", aggfunc="mean")
                .reindex(ACTIVE)
                .dropna(how="all")
            )
            piv.columns = [pd.Timestamp(c + "-01").strftime("%b'%y") for c in piv.columns]
            piv["Average"] = piv.mean(axis=1)
            piv = piv.round(2)
            piv.index = [POLL_LABEL[p] for p in piv.index]
            piv.index.name = "Pollutant"
            st.dataframe(piv.reset_index(), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- tonnes (all pollutants, not limit-based)
st.divider()
# ---------------------------------------------------------------- tonnes (only pollutants with limits)
POLS_AIR = [p for p in ["PM", "NOx", "SO2"] if p in ACTIVE]
AIR_NAMES = {"PM": "Dust", "NOx": "NOx", "SO2": "SOx"}
FLOW = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["stack"]["flue_gas_flow_nm3_per_hr"]
INTERVAL_H = 0.25  # each stored value is a 15-minute average


def with_tonnes(raw: pd.DataFrame) -> pd.DataFrame:
    """Add local-time month/year, financial year label, and tonnes per 15-minute row."""
    if raw.empty:
        return raw
    d = raw.copy()
    local = d["ts"].dt.tz_convert("Asia/Kolkata")
    d["month"] = local.dt.month
    d["year"] = local.dt.year
    d["ym"] = local.dt.strftime("%Y-%m")
    d["fy_start"] = d["year"].where(d["month"] >= 4, d["year"] - 1)
    d["fy_label"] = d["fy_start"].apply(lambda y: f"FY {y}-{(y + 1) % 100:02d}")
    d["tonnes"] = d["value"] * FLOW * INTERVAL_H / 1e9
    return d


if POLS_AIR:
    st.divider()
    st.header("Air emissions (tonnes) by financial year")

    air = with_tonnes(load_data())
    if not air.empty:
        air = air[air["pollutant"].isin(POLS_AIR)]

    if air.empty:
        st.info("No data yet. Run `python -m simulator.generate_history` first.")
    else:
        months_avail = sorted(air["ym"].unique())

        def month_label(ym: str) -> str:
            return pd.Timestamp(ym + "-01").strftime("%b %Y")

        c1, c2 = st.columns(2)
        start_m = c1.selectbox(
            "Start month", months_avail, index=0,
            format_func=month_label, key="air_start",
        )
        end_m = c2.selectbox(
            "End month", months_avail, index=len(months_avail) - 1,
            format_func=month_label, key="air_end",
        )

        if start_m > end_m:
            st.warning("Start month must be the same as or before the end month.")
        else:
            rng = air[(air["ym"] >= start_m) & (air["ym"] <= end_m)]
            fy_tot = rng.groupby(["pollutant", "fy_label"], as_index=False)["tonnes"].sum()

            st.caption(
                f"Range: {month_label(start_m)} to {month_label(end_m)} (IST). "
                f"Tonnes use a flue gas flow of {FLOW:,} Nm³/hr (placeholder in config/settings.yaml). "
                "Financial year runs April to March. A financial year with less than 12 months "
                "in the selected range is partial."
            )

            cols = st.columns(len(POLS_AIR) + 1)
            grand = 0.0
            for col, p in zip(cols, POLS_AIR):
                v = float(fy_tot.loc[fy_tot["pollutant"] == p, "tonnes"].sum())
                grand += v
                col.metric(f"{AIR_NAMES[p]} total", f"{v:,.2f} t")
            cols[-1].metric("All pollutants", f"{grand:,.2f} t")
            st.caption(
                f"Totals for {month_label(start_m)} to {month_label(end_m)}, "
                "summed across every financial year in that range."
            )

            for p in POLS_AIR:
                d = fy_tot[fy_tot["pollutant"] == p].sort_values("fy_label", ascending=False)
                if d.empty:
                    continue
                st.subheader(f"{AIR_NAMES[p]} - absolute emissions")
                fig = go.Figure(go.Bar(
                    x=d["tonnes"],
                    y=d["fy_label"],
                    orientation="h",
                    marker_color="#2f5d5a",
                    text=[f"{v:,.2f}" for v in d["tonnes"]],
                    textposition="outside",
                    cliponaxis=False,
                ))
                fig.update_layout(
                    height=120 + 60 * len(d),
                    margin=dict(l=10, r=80, t=10, b=10),
                    xaxis_title="tonnes",
                    yaxis=dict(autorange="reversed"),
                )
                st.plotly_chart(fig, use_container_width=True, key=f"air_{p}")

    # ---------------------------------------------------------------- year-on-year (same pollutants)
    st.divider()
    st.header("Year-on-year comparison (same month)")

    if air.empty:
        st.info("No data yet.")
    else:
        years = sorted(air["year"].unique())
        c1, c2, c3 = st.columns(3)
        month_num = c1.selectbox(
            "Month",
            list(range(1, 13)),
            index=int(air["month"].max()) - 1,
            format_func=lambda m: pd.Timestamp(2000, m, 1).strftime("%B"),
        )
        year_a = c2.selectbox("Base year", years, index=0)
        year_b = c3.selectbox("Compare year", years, index=len(years) - 1)
        mon = pd.Timestamp(2000, month_num, 1).strftime("%b")

        if year_a == year_b:
            st.warning("Pick two different years to compare.")
        else:
            sel = air[air["month"] == month_num]
            tot = (
                sel.groupby(["pollutant", "year"])["tonnes"].sum()
                .unstack("year")
                .reindex(index=POLS_AIR, columns=[year_a, year_b])
                .fillna(0)
            )
            days = (
                sel.assign(day=sel["ts"].dt.tz_convert("Asia/Kolkata").dt.date)
                .groupby("year")["day"].nunique()
                .reindex([year_a, year_b])
                .fillna(0)
                .astype(int)
            )
            st.caption(
                f"{mon} {year_a}: {days[year_a]} days of data. "
                f"{mon} {year_b}: {days[year_b]} days of data. "
                "Compare totals only when both months are complete."
            )

            fig = go.Figure()
            for y, color in [(year_a, "#9db9b6"), (year_b, "#2f5d5a")]:
                vals = tot[y]
                fig.add_trace(go.Bar(
                    y=[AIR_NAMES[p] for p in POLS_AIR],
                    x=list(vals),
                    orientation="h",
                    name=f"{mon} {y}",
                    marker_color=color,
                    text=[f"{v:,.2f}" for v in vals],
                    textposition="outside",
                    cliponaxis=False,
                ))
            fig.update_layout(
                barmode="group",
                height=460,
                margin=dict(l=10, r=90, t=30, b=10),
                xaxis_title="tonnes",
                yaxis=dict(autorange="reversed"),
                legend=dict(orientation="h", y=1.08),
            )
            st.plotly_chart(fig, use_container_width=True, key="yoy_chart")

            base = tot[year_a].replace(0, float("nan"))
            change = (tot[year_b] - tot[year_a]) / base * 100
            table = pd.DataFrame({
                "Pollutant": [AIR_NAMES[p] for p in POLS_AIR],
                f"{mon} {year_a} (t)": tot[year_a].round(2).values,
                f"{mon} {year_b} (t)": tot[year_b].round(2).values,
                "Change (%)": change.round(1).values,
            })
            st.dataframe(table, use_container_width=True, hide_index=True)