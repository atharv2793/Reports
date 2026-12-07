# import calendar
# from datetime import datetime

# import pandas as pd
# import plotly.graph_objects as go
# import streamlit as st
# import yaml

# from system.ghg.calc import (
#     BASE_UNIT,
#     CONVERSIONS,
#     financial_year,
#     load_table,
#     purchased_tco2e,
#     scope2_tables,
#     to_base,
#     to_mwh,
# )
# from system.ghg.export import summarise, to_excel, to_pdf
# from system.ghg.importer import SOURCES, TEMPLATE_CSV, UNITS, read_upload, validate
# from system.ghg.scope3 import (
#     DIRECT_UNIT,
#     activity_name,
#     activity_options,
#     load_scope3,
#     make_label,
#     tco2e,
# )
# from system.ghg.storage import DEFAULT_FACILITY, connect, existing_keys, insert_rows, read_all

# DB = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["database"]["path"]

# # Scope 3: one stored category value per activity, e.g. "4. Upstream ... | road_freight"
# SCOPE3_CATS = load_scope3()
# S3_OPTIONS = activity_options(SCOPE3_CATS)
# S3_LABEL_ACT = {make_label(n, k): a for n, k, a in S3_OPTIONS}
# S3_CAT_NAMES = list(dict.fromkeys(n for n, _, _ in S3_OPTIONS))
# S3_ACTS_BY_CAT = {}
# for _n, _k, _a in S3_OPTIONS:
#     S3_ACTS_BY_CAT.setdefault(_n, []).append((_k, _a))

# CATEGORIES = {
#     1: ["Coal", "Coke", "Fuel oil", "Natural gas", "Diesel (DG sets)", "Other fuel"],
#     2: ["Electricity purchased", "Purchased steam", "Purchased heating", "Purchased cooling"],
#     3: list(S3_LABEL_ACT.keys()),
# }
# DEFAULT_UNIT = {2: "kWh"}

# # Units accepted per Scope 2 category at save time. Heat and cooling reuse the conversion table.
# SCOPE2_ACCEPTED = {"Electricity purchased": {"kWh": 1, "MWh": 1}}

# ELECTRICITY_EF = 0.716  # tCO2e per MWh, grid electricity
# ENERGY_TYPES = ["Purchased electricity", "Purchased steam", "Purchased heating", "Purchased cooling"]


# def is_duplicate(df: pd.DataFrame, existing: set) -> list[bool]:
#     out = []
#     for r in df.itertuples():
#         key = (r.facility, r.period, int(r.scope), r.category, r.reference)
#         out.append(r.reference != "" and key in existing)
#     return out


# def load_scope(scope: int) -> pd.DataFrame:
#     """All entries for one scope, with financial year added. Scope 2 also gets tCO2e."""
#     conn = connect(DB)
#     data = read_all(conn)
#     conn.close()
#     data = data[data["scope"] == scope].copy()
#     if data.empty:
#         return data
#     data["fy"] = data["period"].apply(financial_year)
#     if scope == 2:
#         tables = scope2_tables()
#         data["tco2e"] = [
#             purchased_tco2e(c, q, u, int(p[:4]), tables)
#             for c, q, u, p in zip(data["category"], data["quantity"], data["unit"], data["period"])
#         ]
#     return data


# def enter_form(scope: int):
#     with st.form(f"ghg_entry_{scope}", clear_on_submit=True):
#         c1, c2, c3 = st.columns(3)
#         facility = c1.text_input("Facility", value=DEFAULT_FACILITY)
#         period = c2.text_input("Period (YYYY-MM)", value=datetime.now().strftime("%Y-%m"))
#         category = c3.selectbox("Category", CATEGORIES[scope])
#         c4, c5 = st.columns(2)
#         qty = c4.number_input("Quantity", min_value=0.0, step=1.0, format="%.2f")
#         unit = c5.selectbox("Unit", UNITS, index=UNITS.index(DEFAULT_UNIT.get(scope, "t")))
#         c6, c7 = st.columns(2)
#         source = c6.selectbox("Source", SOURCES)
#         reference = c7.text_input("Reference (bill no. or ERP doc no.)")
#         submitted = st.form_submit_button("Save entry")

#     if submitted:
#         accepted = SCOPE2_ACCEPTED.get(category) or CONVERSIONS.get(category)
#         if scope == 2 and accepted is not None and unit not in accepted:
#             st.error(
#                 f"{category} accepts only: {', '.join(accepted.keys())}. "
#                 f"You chose {unit}. Nothing was saved."
#             )
#             return

#         row = pd.DataFrame([{
#             "facility": facility, "period": period, "scope": scope, "category": category,
#             "quantity": qty, "unit": unit, "source": source, "reference": reference,
#         }])
#         clean, errors = validate(row)
#         if errors:
#             for e in errors:
#                 st.error(e)
#             return
#         conn = connect(DB)
#         if is_duplicate(clean, existing_keys(conn))[0]:
#             st.warning("This entry already exists (same facility, period, category and reference). Not saved.")
#         else:
#             insert_rows(conn, clean)
#             st.success(f"Saved {qty:,.2f} {unit} of {category} for {clean.loc[0, 'facility']}, {period}.")
#         conn.close()


# def scope3_entry_form():
#     """Scope 3 entry: pick category, then activity. The unit comes from the activity."""
#     st.caption("Choose the category, then the activity. The unit is fixed by the activity.")
#     c1, c2 = st.columns(2)
#     facility = c1.text_input("Facility", value=DEFAULT_FACILITY, key="s3_fac")
#     period = c2.text_input("Period (YYYY-MM)", value=datetime.now().strftime("%Y-%m"), key="s3_period")

#     cat_name = st.selectbox("Category", S3_CAT_NAMES, key="s3_cat_entry")
#     acts = S3_ACTS_BY_CAT[cat_name]
#     act_map = dict(acts)
#     key = st.selectbox(
#         "Activity",
#         [k for k, _ in acts],
#         format_func=lambda k: f"{activity_name(k)} ({act_map[k]['unit']})",
#         key=f"s3_act_entry_{cat_name}",
#     )
#     unit = act_map[key]["unit"]
#     label = make_label(cat_name, key)

#     c3, c4 = st.columns(2)
#     qty = c3.number_input(f"Activity quantity ({unit})", min_value=0.0, step=1.0,
#                           format="%.2f", key="s3_qty")
#     source = c4.selectbox("Source", SOURCES, key="s3_source")
#     reference = st.text_input("Reference (bill no. or ERP doc no.)", key="s3_ref")

#     if st.button("Save entry", key="s3_save"):
#         row = pd.DataFrame([{
#             "facility": facility, "period": period, "scope": 3, "category": label,
#             "quantity": qty, "unit": unit, "source": source, "reference": reference,
#         }])
#         clean, errors = validate(row)
#         if errors:
#             for e in errors:
#                 st.error(e)
#             return
#         conn = connect(DB)
#         if is_duplicate(clean, existing_keys(conn))[0]:
#             st.warning("This entry already exists (same facility, period, category and reference). Not saved.")
#         else:
#             insert_rows(conn, clean)
#             st.success(f"Saved {qty:,.2f} {unit} for {activity_name(key)}, {clean.loc[0, 'facility']}, {period}.")
#         conn.close()


# def scope3_row_errors(df: pd.DataFrame) -> list[str]:
#     """Scope 3 upload checks: category must be a known activity, and the unit must match it."""
#     errs = []
#     for i, r in df.iterrows():
#         row = i + 2
#         act = S3_LABEL_ACT.get(r["category"])
#         if act is None:
#             errs.append(f"Row {row}: category '{r['category']}' is not in the list. Use the exact text from the template.")
#             continue
#         if r["unit"] != act["unit"]:
#             errs.append(f"Row {row}: this activity must use unit {act['unit']}")
#     return errs


# def scope3_template() -> str:
#     lines = ["facility,period,scope,category,quantity,unit,source,reference"]
#     for n, k, a in S3_OPTIONS[:2]:
#         lines.append(f"Main plant,2025-04,3,{make_label(n, k)},10,{a['unit']},ERP,ERP-S3-{k[:8]}")
#     return "\n".join(lines) + "\n"


# def upload_section(scope: int):
#     if scope == 3:
#         st.download_button("Download CSV template", scope3_template(), "ghg_scope3_template.csv", "text/csv")
#         with st.expander("Valid category values for Scope 3 upload"):
#             for lbl, a in S3_LABEL_ACT.items():
#                 st.write(f"{lbl}  (unit: {a['unit']})")
#     else:
#         st.download_button("Download CSV template", TEMPLATE_CSV, "ghg_template.csv", "text/csv")

#     st.caption(
#         "Columns: facility, period (YYYY-MM), scope, category, quantity, "
#         "unit, source (ERP, Bill or Manual), reference. "
#         "Blank facility is saved as 'Main plant'."
#     )
#     up = st.file_uploader("ERP export or bill list (CSV or Excel)",
#                           type=["csv", "xlsx"], key=f"ghg_up_{scope}")
#     if up is None:
#         return

#     raw = read_upload(up)
#     clean, errors = validate(raw)
#     if not errors and scope == 3:
#         errors = scope3_row_errors(clean)
#     if errors:
#         st.error(f"{len(errors)} problem(s) found. Nothing was imported. Fix the file and upload again.")
#         for e in errors[:20]:
#             st.write(f"- {e}")
#         if len(errors) > 20:
#             st.write(f"...and {len(errors) - 20} more.")
#         return

#     conn = connect(DB)
#     dup = is_duplicate(clean, existing_keys(conn))
#     st.write(f"{len(clean)} rows valid. {sum(dup)} already in the register and will be skipped.")
#     st.dataframe(clean.assign(already_in_register=dup), use_container_width=True, hide_index=True)

#     if st.button("Import rows", key=f"ghg_import_{scope}"):
#         new_rows = clean[[not d for d in dup]]
#         n = insert_rows(conn, new_rows) if not new_rows.empty else 0
#         st.success(f"Imported {n} rows.")
#     conn.close()


# def register_section(scope: int):
#     data = load_scope(scope)
#     if data.empty:
#         st.info("No entries for this scope yet. Use Enter data or Upload.")
#         return

#     st.subheader("Summary by facility and financial year")
#     if scope == 2:
#         missing = int(data["tco2e"].isna().sum())
#         if missing:
#             st.warning(
#                 f"{missing} entries have no tCO2e. Check the unit and add the factor for those years "
#                 "in config/ghg_factors.yaml. Steam accepts t; heating and cooling accept GJ, kWh, MWh (and TRh for cooling)."
#             )
#     st.dataframe(
#         summarise(data.assign(mwh=[to_mwh(q, u) for q, u in zip(data["quantity"], data["unit"])]), scope),
#         use_container_width=True, hide_index=True,
#     )

#     st.subheader("Register (every entry, with its source)")
#     st.dataframe(
#         data[["facility", "period", "category", "quantity", "unit", "source", "reference", "entered_at"]],
#         use_container_width=True, hide_index=True,
#     )


# def export_section(scope: int):
#     data = load_scope(scope)
#     if data.empty:
#         st.info("Nothing to export for this scope yet.")
#         return

#     c1, c2 = st.columns(2)
#     facilities = ["All facilities"] + sorted(data["facility"].unique())
#     fac = c1.selectbox("Facility", facilities, key=f"exp_fac_{scope}")
#     fys = ["All financial years"] + sorted(data["fy"].unique())
#     fy = c2.selectbox("Financial year", fys, key=f"exp_fy_{scope}")

#     view = data
#     if fac != "All facilities":
#         view = view[view["facility"] == fac]
#     if fy != "All financial years":
#         view = view[view["fy"] == fy]

#     st.caption(f"{len(view)} entries selected for export.")
#     st.dataframe(view[["facility", "period", "category", "quantity", "unit", "source", "reference"]],
#                  use_container_width=True, hide_index=True)

#     slug = f"ghg_scope{scope}_{fy.replace(' ', '_').replace('/', '-')}"
#     d1, d2 = st.columns(2)
#     d1.download_button(
#         "Download Excel",
#         data=to_excel(view, scope),
#         file_name=f"{slug}.xlsx",
#         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#         key=f"dl_xlsx_{scope}",
#     )
#     d2.download_button(
#         "Download PDF",
#         data=to_pdf(view, scope, title=f"GHG Scope {scope} report: {fac}, {fy}"),
#         file_name=f"{slug}.pdf",
#         mime="application/pdf",
#         key=f"dl_pdf_{scope}",
#     )


# def scope3_data() -> tuple[pd.DataFrame, int]:
#     """Scope 3 register with category, activity, financial year and approved tCO2e per row.
#     Returns (data, number of rows whose category is no longer in the list)."""
#     data = load_scope(3)
#     if data.empty:
#         return data, 0
#     info = {make_label(n, k): (n, k, a) for n, k, a in S3_OPTIONS}
#     parts = [info.get(lbl) for lbl in data["category"]]
#     data = data.assign(
#         cat_name=[p[0] if p else None for p in parts],
#         act_key=[p[1] if p else None for p in parts],
#         act_cfg=[p[2] if p else None for p in parts],
#     )
#     unmapped = int(data["cat_name"].isna().sum())
#     data = data[data["cat_name"].notna()].copy()
#     data["tco2e"] = pd.Series(
#         [tco2e(q, u, a) for q, u, a in zip(data["quantity"], data["unit"], data["act_cfg"])],
#         index=data.index, dtype="float",
#     )
#     return data, unmapped


# def scope3_matrix(calc: pd.DataFrame, col: str, col_label, title: str):
#     """Categories down the side, periods (or years) across the top, tCO2e in each cell."""
#     st.subheader(title)
#     if calc.empty:
#         st.info("No approved tCO₂e yet for this table.")
#         return
#     pv = calc.pivot_table(index="cat_name", columns=col, values="tco2e", aggfunc="sum")
#     pv = pv.reindex(S3_CAT_NAMES)
#     pv.columns = [col_label(c) for c in pv.columns]
#     pv["Total"] = pv.sum(axis=1)
#     pv.loc["Total"] = pv.sum(axis=0)
#     pv = pv.round(2).reset_index().rename(columns={"cat_name": "Category"})
#     st.dataframe(pv, use_container_width=True, hide_index=True)


# def month_short(ym: str) -> str:
#     return pd.Timestamp(ym + "-01").strftime("%b'%y")


# def scope3_analytics(data: pd.DataFrame):
#     if data.empty:
#         st.info("No Scope 3 entries yet. Use Enter data or Upload.")
#         return

#     cat = st.selectbox("Category", S3_CAT_NAMES, key="s3_cat_an")
#     sel = data[data["cat_name"] == cat]

#     act_rows = []
#     for key, a in S3_ACTS_BY_CAT[cat]:
#         if a["unit"] == DIRECT_UNIT:
#             fs = "reported value (no factor)"
#         elif a.get("factor") is None:
#             fs = "factor not set"
#         else:
#             fs = f"{a['factor']} {a.get('factor_unit') or ''}".strip()
#         act_rows.append({"Activity": activity_name(key), "Unit": a["unit"], "Factor": fs})
#     with st.expander("Activities in this category"):
#         st.dataframe(pd.DataFrame(act_rows), use_container_width=True, hide_index=True)

#     if sel.empty:
#         st.info("No entries for this category yet.")
#     else:
#         calc = sel.dropna(subset=["tco2e"])
#         not_calc = len(sel) - len(calc)
#         if not_calc:
#             st.warning(
#                 f"{not_calc} entries have no tCO₂e (factor not set, or unit does not match the activity). "
#                 "They are excluded from the totals."
#             )

#         m1, m2, m3 = st.columns(3)
#         m1.metric("Total emissions (approved)", f"{calc['tco2e'].sum():,.2f} tCO₂e")
#         m2.metric("Entries", f"{len(sel)}")
#         m3.metric("Financial years covered", f"{sel['fy'].nunique()}")

#         monthly = calc.groupby("period", as_index=False)["tco2e"].sum().sort_values("period")
#         if not monthly.empty:
#             fig = go.Figure(go.Bar(
#                 x=monthly["period"], y=monthly["tco2e"],
#                 marker_color="#2f5d5a", name="tCO2e",
#             ))
#             fig.update_layout(
#                 height=350, margin=dict(l=10, r=10, t=40, b=10),
#                 title=f"{cat}: tCO₂e by month",
#                 xaxis_title="Month", yaxis_title="tCO₂e",
#             )
#             st.plotly_chart(fig, use_container_width=True, key=f"s3_month_chart_{cat}")

#         st.subheader("Month-wise")
#         mt = sel.groupby("period").agg(
#             tco2e=("tco2e", "sum"),
#             entries=("quantity", "count"),
#             not_calculated=("tco2e", lambda s: int(s.isna().sum())),
#         ).reset_index().sort_values("period")
#         mt.columns = ["Month", "tCO₂e (approved)", "Entries", "Not calculated"]
#         st.dataframe(mt.round(2), use_container_width=True, hide_index=True)

#         st.subheader("Year-wise (financial year, April to March)")
#         yt = sel.groupby("fy").agg(
#             tco2e=("tco2e", "sum"),
#             entries=("quantity", "count"),
#             not_calculated=("tco2e", lambda s: int(s.isna().sum())),
#         ).reset_index().sort_values("fy")
#         yt.columns = ["Financial year", "tCO₂e (approved)", "Entries", "Not calculated"]
#         st.dataframe(yt.round(2), use_container_width=True, hide_index=True)

#         st.subheader("Activity breakdown")
#         ab = sel.groupby("act_key").agg(
#             quantity=("quantity", "sum"),
#             tco2e=("tco2e", "sum"),
#             unit=("unit", "first"),
#         ).reset_index()
#         ab["Activity"] = ab["act_key"].map(activity_name)
#         ab = ab[["Activity", "quantity", "unit", "tco2e"]]
#         ab.columns = ["Activity", "Activity data", "Unit", "tCO₂e (approved)"]
#         st.dataframe(ab.round(2), use_container_width=True, hide_index=True)

#     calc_all = data.dropna(subset=["tco2e"])
#     scope3_matrix(calc_all, "period", month_short, "Category by month: tCO₂e (approved)")
#     scope3_matrix(calc_all, "fy", str, "Category by year: tCO₂e (approved), financial year")


# def electricity_by_month() -> pd.DataFrame:
#     """Scope 2 electricity from the register, summed to MWh per year and month."""
#     conn = connect(DB)
#     data = read_all(conn)
#     conn.close()
#     data = data[(data["scope"] == 2) & (data["category"] == "Electricity purchased")].copy()
#     if data.empty:
#         return pd.DataFrame(columns=["year", "month", "mwh"])
#     data["mwh"] = [to_mwh(q, u) or 0.0 for q, u in zip(data["quantity"], data["unit"])]
#     data["year"] = data["period"].str[:4].astype(int)
#     data["month"] = data["period"].str[5:7].astype(int)
#     return data.groupby(["year", "month"], as_index=False)["mwh"].sum()


# def electricity_calculator():
#     monthly = electricity_by_month()
#     years = sorted(monthly["year"].unique()) or [datetime.now().year]

#     c1, c2 = st.columns(2)
#     year = c1.selectbox("Year", years, index=len(years) - 1, key="calc_year")
#     month = c2.selectbox(
#         "Month",
#         list(range(1, 13)),
#         index=datetime.now().month - 1,
#         format_func=lambda m: calendar.month_name[m],
#         key="calc_month",
#     )

#     match = monthly[(monthly["year"] == year) & (monthly["month"] == month)]
#     register_mwh = float(match["mwh"].sum()) if not match.empty else 0.0

#     kwh = st.number_input(
#         "Electricity consumed (kWh)",
#         min_value=0.0,
#         value=round(register_mwh * 1000, 1),
#         step=100.0,
#         format="%.1f",
#         key=f"calc_kwh_{year}_{month}",
#     )
#     if register_mwh > 0:
#         st.caption("Pre-filled from register entries for this month. You can change it.")
#     else:
#         st.caption("No register entries for this month. Enter the consumption manually.")

#     mwh = kwh / 1000
#     tco2e_val = mwh * ELECTRICITY_EF
#     m1, m2, m3 = st.columns(3)
#     m1.metric("Electricity consumed", f"{kwh:,.1f} kWh")
#     m2.metric("Electricity consumed", f"{mwh:,.3f} MWh")
#     m3.metric("Scope 2 emissions", f"{tco2e_val:,.2f} tCO₂e")
#     st.caption(f"{calendar.month_name[month]} {year}. Emission factor: {ELECTRICITY_EF} tCO₂e/MWh.")

#     st.subheader(f"{year}: month by month")
#     yr = monthly[monthly["year"] == year].copy()
#     if yr.empty:
#         st.info(f"No electricity entries for {year}.")
#         return

#     yr["Month"] = yr["month"].apply(lambda m: calendar.month_name[m])
#     yr["Electricity (MWh)"] = yr["mwh"].round(3)
#     yr["Scope 2 (tCO₂e)"] = (yr["mwh"] * ELECTRICITY_EF).round(2)
#     st.dataframe(
#         yr[["Month", "Electricity (MWh)", "Scope 2 (tCO₂e)"]],
#         use_container_width=True, hide_index=True,
#     )
#     st.metric(
#         f"{year} total",
#         f"{yr['Scope 2 (tCO₂e)'].sum():,.2f} tCO₂e",
#         f"{yr['Electricity (MWh)'].sum():,.3f} MWh",
#     )


# def purchased_calculator(category: str, table_key: str, qty_label: str, ef_text: str):
#     """Steam, heating or cooling. Shows every saved row, and marks which ones are counted."""
#     base = BASE_UNIT[category]
#     accepted = ", ".join(CONVERSIONS[category].keys())

#     conn = connect(DB)
#     raw = read_all(conn)
#     conn.close()
#     raw = raw[(raw["scope"] == 2) & (raw["category"] == category)].copy()

#     if raw.empty:
#         all_rows = raw
#         monthly = pd.DataFrame(columns=["year", "month", "qty"])
#     else:
#         raw["qty"] = [to_base(category, q, u) for q, u in zip(raw["quantity"], raw["unit"])]
#         raw["counted"] = raw["qty"].notna()
#         raw["year"] = raw["period"].str[:4].astype(int)
#         raw["month"] = raw["period"].str[5:7].astype(int)
#         all_rows = raw
#         counted = raw[raw["counted"]]
#         monthly = counted.groupby(["year", "month"], as_index=False)["qty"].sum()

#     factors = load_table(table_key)
#     years = sorted(set(all_rows["year"]) | set(factors.keys())) if not all_rows.empty else []
#     years = years or [datetime.now().year]

#     c1, c2 = st.columns(2)
#     year = c1.selectbox("Year", years, index=len(years) - 1, key=f"{table_key}_year")
#     month = c2.selectbox(
#         "Month",
#         list(range(1, 13)),
#         index=datetime.now().month - 1,
#         format_func=lambda m: calendar.month_name[m],
#         key=f"{table_key}_month",
#     )

#     match = monthly[(monthly["year"] == year) & (monthly["month"] == month)]
#     register_qty = float(match["qty"].sum()) if not match.empty else 0.0

#     qty = st.number_input(
#         f"{qty_label} ({base})",
#         min_value=0.0,
#         value=round(register_qty, 2),
#         step=1.0,
#         format="%.2f",
#         key=f"{table_key}_qty_{year}_{month}",
#     )
#     st.caption(
#         f"Accepted units: {accepted}. Entries in other units are not counted. "
#         + ("Pre-filled from register entries for this month. You can change it."
#            if register_qty > 0 else "No register entries for this month. Enter the quantity manually.")
#     )

#     factor = factors.get(year)
#     m1, m2 = st.columns(2)
#     m1.metric(qty_label, f"{qty:,.2f} {base}")
#     if factor is None:
#         m2.metric(f"{category} emissions", "factor not set")
#         st.warning(f"No factor for {year} in config/ghg_factors.yaml under '{table_key}'.")
#     else:
#         m2.metric(f"{category} emissions", f"{qty * factor:,.2f} tCO₂e")
#     st.caption(f"{calendar.month_name[month]} {year}. Emission factor: {factor} {ef_text}.")

#     st.subheader(f"{year}: month by month")
#     yr = monthly[monthly["year"] == year].copy()
#     if yr.empty:
#         st.info(f"No counted {category.lower()} entries for {year}.")
#     else:
#         yr["Month"] = yr["month"].apply(lambda m: calendar.month_name[m])
#         yr["Quantity"] = yr["qty"].round(2)
#         yr["tCO₂e"] = (yr["qty"] * factor).round(2) if factor is not None else float("nan")
#         st.dataframe(
#             yr[["Month", "Quantity", "tCO₂e"]].rename(columns={"Quantity": f"Quantity ({base})"}),
#             use_container_width=True, hide_index=True,
#         )

#     st.subheader(f"{year}: saved entries for {category.lower()}")
#     rows = all_rows[all_rows["year"] == year] if not all_rows.empty else all_rows
#     if rows.empty:
#         st.info(f"No saved {category.lower()} entries for {year}.")
#         return
#     skipped = int((~rows["counted"]).sum())
#     if skipped:
#         st.warning(
#             f"{skipped} saved row(s) use a unit this category does not accept "
#             f"({accepted}), so they are not counted. Re-enter them with an accepted unit."
#         )
#     show = rows[["period", "quantity", "unit", "counted", "reference"]].rename(columns={
#         "period": "Period", "quantity": "Quantity", "unit": "Unit",
#         "counted": "Counted", "reference": "Reference",
#     })
#     st.dataframe(show.sort_values("Period"), use_container_width=True, hide_index=True)


# def calculator():
#     st.subheader("Emissions calculator")
#     tab_elec, tab_steam, tab_heat, tab_cool = st.tabs(ENERGY_TYPES)
#     with tab_elec:
#         electricity_calculator()
#     with tab_steam:
#         purchased_calculator(
#             "Purchased steam", "steam_tco2e_per_t",
#             "Steam purchased", "tCO₂e per tonne of steam",
#         )
#     with tab_heat:
#         purchased_calculator(
#             "Purchased heating", "heating_tco2e_per_gj",
#             "Heat purchased", "tCO₂e per GJ",
#         )
#     with tab_cool:
#         purchased_calculator(
#             "Purchased cooling", "cooling_tco2e_per_gj",
#             "Cooling purchased", "tCO₂e per GJ",
#         )


# def scope1_placeholder():
#     st.subheader("Scope 1: direct emissions")
#     st.info("Not set up yet. This section will hold the on-site fuel and process emission calculation.")
#     st.markdown(
#         "**Planned contents**\n"
#         "- Fuel combustion on site (coal, coke, fuel oil, natural gas, diesel)\n"
#         "- Process emissions from the furnaces\n"
#         "- Gases: CO₂, CH₄, N₂O, with GWP values (AR5 or AR6, to be chosen)\n"
#         "- Total in tCO₂e by month and financial year"
#     )


# def scope2_section():
#     st.caption("Scope 2: purchased energy.")
#     calculator()

#     st.divider()
#     st.header("Scope 2 register")
#     tab_enter, tab_upload, tab_register, tab_export = st.tabs(
#         ["Enter data", "Upload ERP / bills", "Register and summary", "Export Excel / PDF"]
#     )
#     with tab_enter:
#         enter_form(2)
#     with tab_upload:
#         upload_section(2)
#     with tab_register:
#         register_section(2)
#     with tab_export:
#         export_section(2)


# def scope3_section():
#     st.caption(
#         "Scope 3: value chain emissions. All 15 categories are optional. "
#         "Totals use approved factors only. Entries without a factor are counted but not totalled."
#     )
#     data, unmapped = scope3_data()
#     if unmapped:
#         st.warning(
#             f"{unmapped} older entries use category names that are no longer in the list. "
#             "They are in the register but not in these totals. Re-enter them under the matching activity."
#         )

#     tab_analysis, tab_enter, tab_upload, tab_register, tab_export = st.tabs(
#         ["Analytics by category", "Enter data", "Upload ERP / bills", "Register", "Export Excel / PDF"]
#     )
#     with tab_analysis:
#         scope3_analytics(data)
#     with tab_enter:
#         scope3_entry_form()
#     with tab_upload:
#         upload_section(3)
#     with tab_register:
#         register_section(3)
#     with tab_export:
#         export_section(3)


# def monthly_by_scope(s: pd.DataFrame) -> pd.Series:
#     """Sum of tco2e per period, or an empty series if the frame has no calculated values."""
#     if s.empty or "tco2e" not in s.columns:
#         return pd.Series(dtype=float)
#     return s.groupby("period")["tco2e"].sum()


# def all_scopes_monthly() -> pd.DataFrame:
#     """One row per month (YYYY-MM) with Scope 2 and Scope 3 tCO2e. Scope 1 is not calculated yet."""
#     s2 = monthly_by_scope(load_scope(2))
#     s3_data, _ = scope3_data()
#     s3 = monthly_by_scope(s3_data)
#     m = pd.concat([s2.rename("Scope 2"), s3.rename("Scope 3")], axis=1).fillna(0.0)
#     if m.empty:
#         return pd.DataFrame(columns=["period", "year", "month", "Scope 2", "Scope 3"])
#     m = m.reset_index().rename(columns={"index": "period"})
#     m["year"] = m["period"].str[:4].astype(int)
#     m["month"] = m["period"].str[5:7].astype(int)
#     return m


# def all_scopes_section():
#     st.caption(
#         "All scopes combined. Scope 2 uses the electricity, steam, heating and cooling registers with their factors. "
#         "Scope 3 uses approved factors only. Scope 1 is not calculated yet, so it shows 0."
#     )
#     SCOPE_COLORS = {
#         "Scope 1": "rgb(31, 119, 180)",
#         "Scope 2": "rgb(255, 127, 14)",
#         "Scope 3": "rgb(44, 160, 44)",
#     }

#     m = all_scopes_monthly()
#     if m.empty:
#         st.info("No Scope 2 or Scope 3 data yet. Enter data in the Scope 2 or Scope 3 tabs first.")
#         return

#     years = sorted(m["year"].unique())
#     year = st.selectbox("Year", years, index=len(years) - 1, key="all_year")

#     yr = m[m["year"] == year][["month", "Scope 2", "Scope 3"]]
#     full = pd.DataFrame({"month": range(1, 13)}).merge(yr, on="month", how="left").fillna(0.0)
#     full["Scope 1"] = 0.0
#     full["Month"] = [calendar.month_abbr[mo] for mo in full["month"]]
#     full["Total"] = full["Scope 1"] + full["Scope 2"] + full["Scope 3"]

#     year_total = float(full["Total"].sum())
#     months_with = full[full["Total"] > 0]
#     avg_total = float(months_with["Total"].mean()) if not months_with.empty else 0.0

#     m1, m2, m3 = st.columns(3)
#     m1.metric(f"{year} total", f"{year_total:,.2f} tCO₂e")
#     m2.metric("Average per month (months with data)", f"{avg_total:,.2f} tCO₂e")
#     m3.metric("Months with data", f"{len(months_with)} of 12")

#     fig = go.Figure()
#     for scope_name in ["Scope 1", "Scope 2", "Scope 3"]:
#         fig.add_trace(go.Bar(
#             x=full["Month"],
#             y=full[scope_name],
#             name=scope_name,
#             marker_color=SCOPE_COLORS[scope_name],
#         ))
#     fig.update_layout(
#         barmode="stack",
#         height=480,
#         margin=dict(l=10, r=10, t=70, b=90),
#         title=dict(text=f"Total tCO₂e by month, {year}", x=0, y=0.97),
#         xaxis_title="Month",
#         yaxis_title="tCO₂e",
#         legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="left", x=0, title_text=""),
#     )
#     st.plotly_chart(fig, use_container_width=True, key=f"all_stack_{year}")

#     st.subheader(f"{year}: month-wise emissions (tCO₂e)")
#     table = full[["Month", "Scope 1", "Scope 2", "Scope 3", "Total"]].copy()
#     avg_row = {
#         "Month": "Average",
#         "Scope 1": round(float(months_with["Scope 1"].mean()) if not months_with.empty else 0.0, 2),
#         "Scope 2": round(float(months_with["Scope 2"].mean()) if not months_with.empty else 0.0, 2),
#         "Scope 3": round(float(months_with["Scope 3"].mean()) if not months_with.empty else 0.0, 2),
#         "Total": round(avg_total, 2),
#     }
#     table = pd.concat([table.round(2), pd.DataFrame([avg_row])], ignore_index=True)
#     st.dataframe(table, use_container_width=True, hide_index=True)
#     st.caption("Average is taken over months that have data. Scope 1 stays 0 until it is calculated.")


# def render_ghg():
#     """Green House Gas view: All scopes, or one scope at a time."""
#     scope = st.selectbox(
#         "Scope",
#         ["All scopes", "Scope 1", "Scope 2", "Scope 3"],
#         index=0,
#         key="ghg_scope",
#     )

#     if scope == "All scopes":
#         all_scopes_section()
#     elif scope == "Scope 1":
#         scope1_placeholder()
#     elif scope == "Scope 2":
#         scope2_section()
#     else:
#         scope3_section()


import calendar
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml

from system.ghg.calc import (
    CONVERSIONS,
    financial_year,
    load_table,
    purchased_tco2e,
    scope2_tables,
    to_base,
    to_mwh,
)
from system.ghg.export import summarise, to_excel, to_pdf
from system.ghg.importer import SOURCES, TEMPLATE_CSV, UNITS, read_upload, validate
from dashboard.scope1_app import render_scope1
from system.ghg.scope3 import (
    DIRECT_UNIT,
    activity_name,
    activity_options,
    load_scope3,
    make_label,
    tco2e,
)
from system.ghg.storage import DEFAULT_FACILITY, connect, existing_keys, insert_rows, read_all

DB = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["database"]["path"]

# Scope 3: one stored category value per activity, e.g. "4. Upstream ... | road_freight"
SCOPE3_CATS = load_scope3()
S3_OPTIONS = activity_options(SCOPE3_CATS)
S3_LABEL_ACT = {make_label(n, k): a for n, k, a in S3_OPTIONS}
S3_CAT_NAMES = list(dict.fromkeys(n for n, _, _ in S3_OPTIONS))
S3_ACTS_BY_CAT = {}
for _n, _k, _a in S3_OPTIONS:
    S3_ACTS_BY_CAT.setdefault(_n, []).append((_k, _a))

CATEGORIES = {
    1: ["Coal", "Coke", "Fuel oil", "Natural gas", "Diesel (DG sets)", "Other fuel"],
    3: list(S3_LABEL_ACT.keys()),
}
DEFAULT_UNIT = {2: "kWh"}

# Scope 2 energy types. Each one sets the register category, the units the user may pick,
# the main unit the result is shown in, and the factor table in ghg_factors.yaml.
ENERGY = {
    "Electricity": {
        "category": "Electricity purchased",
        "units": ["kWh", "MWh"],
        "main": "MWh",
        "factor_unit": "tCO₂e per MWh",
        "table": "electricity_grid_tco2e_per_mwh",
    },
    "Steam": {
        "category": "Purchased steam",
        "units": list(CONVERSIONS["Purchased steam"].keys()),
        "main": "t",
        "factor_unit": "tCO₂e per tonne of steam",
        "table": "steam_tco2e_per_t",
    },
    "Heating": {
        "category": "Purchased heating",
        "units": list(CONVERSIONS["Purchased heating"].keys()),
        "main": "GJ",
        "factor_unit": "tCO₂e per GJ",
        "table": "heating_tco2e_per_gj",
    },
    "Cooling": {
        "category": "Purchased cooling",
        "units": list(CONVERSIONS["Purchased cooling"].keys()),
        "main": "GJ",
        "factor_unit": "tCO₂e per GJ",
        "table": "cooling_tco2e_per_gj",
    },
}
CATEGORY_LABEL = {cfg["category"]: name for name, cfg in ENERGY.items()}
YEARS = list(range(2024, 2031))


def is_duplicate(df: pd.DataFrame, existing: set) -> list[bool]:
    out = []
    for r in df.itertuples():
        key = (r.facility, r.period, int(r.scope), r.category, r.reference)
        out.append(r.reference != "" and key in existing)
    return out


def load_scope(scope: int) -> pd.DataFrame:
    """All entries for one scope, with financial year added. Scope 2 also gets tCO2e."""
    conn = connect(DB)
    data = read_all(conn)
    conn.close()
    data = data[data["scope"] == scope].copy()
    if data.empty:
        return data
    data["fy"] = data["period"].apply(financial_year)
    if scope == 2:
        tables = scope2_tables()
        data["tco2e"] = [
            purchased_tco2e(c, q, u, int(p[:4]), tables)
            for c, q, u, p in zip(data["category"], data["quantity"], data["unit"], data["period"])
        ]
    return data


def to_main(energy: str, qty: float, unit: str) -> float | None:
    """Convert the consumed quantity to the main unit of its energy type (MWh, t or GJ)."""
    if energy == "Electricity":
        return to_mwh(qty, unit)
    return to_base(ENERGY[energy]["category"], qty, unit)


def factor_for(energy: str, year: int) -> float | None:
    return load_table(ENERGY[energy]["table"]).get(year)


def default_index(options: list[int]) -> int:
    now = datetime.now().year
    return options.index(now) if now in options else len(options) - 1


def energy_entry_section():
    st.subheader("Record energy purchase")
    st.caption(
        "Enter the amount as billed. The app converts it to the main unit and calculates tCO₂e "
        "from the factor for that year. Nothing is calculated from a separate box."
    )

    c1, c2, c3 = st.columns(3)
    facility = c1.text_input("Facility", value=DEFAULT_FACILITY, key="e_fac")
    year = c2.selectbox("Year", YEARS, index=default_index(YEARS), key="e_year")
    month = c3.selectbox(
        "Month", list(range(1, 13)),
        index=datetime.now().month - 1,
        format_func=lambda m: calendar.month_name[m],
        key="e_month",
    )

    c4, c5, c6 = st.columns(3)
    energy = c4.selectbox("Energy type", list(ENERGY.keys()), key="e_energy")
    cfg = ENERGY[energy]
    unit = c5.selectbox("Unit", cfg["units"], key=f"e_unit_{energy}")
    qty = c6.number_input(
        f"Consumed ({unit})", min_value=0.0, step=1.0, format="%.2f",
        key=f"e_qty_{energy}_{unit}",
    )

    main = to_main(energy, qty, unit)
    factor = factor_for(energy, year)
    if main is None:
        st.error(f"{energy} does not accept {unit}.")
    else:
        st.caption(f"Converted internally: {qty:,.2f} {unit} = {main:,.4f} {cfg['main']}")

    m1, m2, m3 = st.columns(3)
    m1.metric("Quantity (main unit)", f"{main:,.3f} {cfg['main']}" if main is not None else "not valid")
    m2.metric("Factor used", f"{factor} {cfg['factor_unit']}" if factor is not None else "not set")
    if main is not None and factor is not None:
        m3.metric("Generation", f"{main * factor:,.2f} tCO₂e")
    else:
        m3.metric("Generation", "factor not set" if factor is None else "not valid")
    if factor is None:
        st.warning(f"No {energy.lower()} factor for {year} in config/ghg_factors.yaml. You can still save the entry.")

    c7, c8 = st.columns(2)
    source = c7.selectbox("Source", SOURCES, key="e_source")
    reference = c8.text_input("Reference (bill no. or ERP doc no.)", key="e_ref")

    if st.button("Save entry", key="e_save"):
        if not reference.strip():
            st.error("Reference is required (bill number or ERP document number). Nothing was saved.")
            return
        if unit not in cfg["units"]:
            st.error(f"{energy} accepts only: {', '.join(cfg['units'])}. Nothing was saved.")
            return

        period = f"{year}-{month:02d}"
        row = pd.DataFrame([{
            "facility": facility, "period": period, "scope": 2, "category": cfg["category"],
            "quantity": qty, "unit": unit, "source": source, "reference": reference.strip(),
        }])
        clean, errors = validate(row)
        if errors:
            for e in errors:
                st.error(e)
            return

        conn = connect(DB)
        if is_duplicate(clean, existing_keys(conn))[0]:
            st.warning("This entry already exists (same facility, period, category and reference). Not saved.")
        else:
            insert_rows(conn, clean)
            tco = main * factor if (main is not None and factor is not None) else None
            tco_text = f"{tco:,.2f} tCO₂e" if tco is not None else "no tCO₂e (factor not set)"
            st.success(
                f"Saved {qty:,.2f} {unit} of {energy.lower()} for {facility}, "
                f"{calendar.month_name[month]} {year}. Generation: {tco_text}."
            )
        conn.close()


def scope2_results():
    """Year and month results from the register, built from the same stored rows."""
    st.subheader("Results by year and month")
    data = load_scope(2)
    if data.empty:
        st.info("No Scope 2 entries yet. Record an energy purchase above.")
        return

    years = sorted(data["period"].str[:4].astype(int).unique())
    sel_year = st.selectbox("Results for year", years, index=len(years) - 1, key="res_year")
    d = data[data["period"].str.startswith(str(sel_year))].copy()
    if d.empty:
        st.info(f"No Scope 2 entries for {sel_year}.")
        return

    missing = int(d["tco2e"].isna().sum())
    if missing:
        st.warning(
            f"{missing} entries for {sel_year} have no tCO₂e (factor not set, or unit not accepted). "
            "They are excluded from the table."
        )

    total = float(d["tco2e"].sum())
    st.metric(f"{sel_year} total generation", f"{total:,.2f} tCO₂e")

    d["mnum"] = d["period"].str[5:7].astype(int)
    pv = d.pivot_table(index="mnum", columns="category", values="tco2e", aggfunc="sum")
    if pv.empty:
        st.info("No calculated values for this year yet.")
        return
    pv = pv.reindex(range(1, 13)).fillna(0.0)
    pv = pv[pv.sum(axis=1) > 0]
    pv = pv.rename(columns={c: f"{CATEGORY_LABEL.get(c, c)} (tCO₂e)" for c in pv.columns})
    pv["Total (tCO₂e)"] = pv.sum(axis=1)
    pv.index = [calendar.month_name[m] for m in pv.index]
    pv.index.name = "Month"
    pv.loc["Total"] = pv.sum(axis=0)
    st.dataframe(pv.round(2).reset_index(), use_container_width=True, hide_index=True)


def scope3_entry_form():
    """Scope 3 entry: pick category, then activity. The unit comes from the activity."""
    st.caption("Choose the category, then the activity. The unit is fixed by the activity.")
    c1, c2 = st.columns(2)
    facility = c1.text_input("Facility", value=DEFAULT_FACILITY, key="s3_fac")
    period = c2.text_input("Period (YYYY-MM)", value=datetime.now().strftime("%Y-%m"), key="s3_period")

    cat_name = st.selectbox("Category", S3_CAT_NAMES, key="s3_cat_entry")
    acts = S3_ACTS_BY_CAT[cat_name]
    act_map = dict(acts)
    key = st.selectbox(
        "Activity",
        [k for k, _ in acts],
        format_func=lambda k: f"{activity_name(k)} ({act_map[k]['unit']})",
        key=f"s3_act_entry_{cat_name}",
    )
    unit = act_map[key]["unit"]
    label = make_label(cat_name, key)

    c3, c4 = st.columns(2)
    qty = c3.number_input(f"Activity quantity ({unit})", min_value=0.0, step=1.0,
                          format="%.2f", key="s3_qty")
    source = c4.selectbox("Source", SOURCES, key="s3_source")
    reference = st.text_input("Reference (bill no. or ERP doc no.)", key="s3_ref")

    if st.button("Save entry", key="s3_save"):
        row = pd.DataFrame([{
            "facility": facility, "period": period, "scope": 3, "category": label,
            "quantity": qty, "unit": unit, "source": source, "reference": reference,
        }])
        clean, errors = validate(row)
        if errors:
            for e in errors:
                st.error(e)
            return
        conn = connect(DB)
        if is_duplicate(clean, existing_keys(conn))[0]:
            st.warning("This entry already exists (same facility, period, category and reference). Not saved.")
        else:
            insert_rows(conn, clean)
            st.success(f"Saved {qty:,.2f} {unit} for {activity_name(key)}, {clean.loc[0, 'facility']}, {period}.")
        conn.close()


def scope3_row_errors(df: pd.DataFrame) -> list[str]:
    """Scope 3 upload checks: category must be a known activity, and the unit must match it."""
    errs = []
    for i, r in df.iterrows():
        row = i + 2
        act = S3_LABEL_ACT.get(r["category"])
        if act is None:
            errs.append(f"Row {row}: category '{r['category']}' is not in the list. Use the exact text from the template.")
            continue
        if r["unit"] != act["unit"]:
            errs.append(f"Row {row}: this activity must use unit {act['unit']}")
    return errs


def scope3_template() -> str:
    lines = ["facility,period,scope,category,quantity,unit,source,reference"]
    for n, k, a in S3_OPTIONS[:2]:
        lines.append(f"Main plant,2025-04,3,{make_label(n, k)},10,{a['unit']},ERP,ERP-S3-{k[:8]}")
    return "\n".join(lines) + "\n"


def upload_section(scope: int):
    if scope == 3:
        st.download_button("Download CSV template", scope3_template(), "ghg_scope3_template.csv", "text/csv")
        with st.expander("Valid category values for Scope 3 upload"):
            for lbl, a in S3_LABEL_ACT.items():
                st.write(f"{lbl}  (unit: {a['unit']})")
    else:
        st.download_button("Download CSV template", TEMPLATE_CSV, "ghg_template.csv", "text/csv")

    st.caption(
        "Columns: facility, period (YYYY-MM), scope, category, quantity, "
        "unit, source (ERP, Bill or Manual), reference. "
        "Blank facility is saved as 'Main plant'."
    )
    up = st.file_uploader("ERP export or bill list (CSV or Excel)",
                          type=["csv", "xlsx"], key=f"ghg_up_{scope}")
    if up is None:
        return

    raw = read_upload(up)
    clean, errors = validate(raw)
    if not errors and scope == 3:
        errors = scope3_row_errors(clean)
    if errors:
        st.error(f"{len(errors)} problem(s) found. Nothing was imported. Fix the file and upload again.")
        for e in errors[:20]:
            st.write(f"- {e}")
        if len(errors) > 20:
            st.write(f"...and {len(errors) - 20} more.")
        return

    conn = connect(DB)
    dup = is_duplicate(clean, existing_keys(conn))
    st.write(f"{len(clean)} rows valid. {sum(dup)} already in the register and will be skipped.")
    st.dataframe(clean.assign(already_in_register=dup), use_container_width=True, hide_index=True)

    if st.button("Import rows", key=f"ghg_import_{scope}"):
        new_rows = clean[[not d for d in dup]]
        n = insert_rows(conn, new_rows) if not new_rows.empty else 0
        st.success(f"Imported {n} rows.")
    conn.close()


def register_section(scope: int):
    data = load_scope(scope)
    if data.empty:
        st.info("No entries for this scope yet. Use Enter data or Upload.")
        return

    st.subheader("Summary by facility and financial year")
    if scope == 2:
        missing = int(data["tco2e"].isna().sum())
        if missing:
            st.warning(
                f"{missing} entries have no tCO2e. Check the unit and add the factor for those years "
                "in config/ghg_factors.yaml. Steam accepts t; heating and cooling accept GJ, kWh, MWh (and TRh for cooling)."
            )
    st.dataframe(
        summarise(data.assign(mwh=[to_mwh(q, u) for q, u in zip(data["quantity"], data["unit"])]), scope),
        use_container_width=True, hide_index=True,
    )

    st.subheader("Register (every entry, with its source)")
    st.dataframe(
        data[["facility", "period", "category", "quantity", "unit", "source", "reference", "entered_at"]],
        use_container_width=True, hide_index=True,
    )


def export_section(scope: int):
    data = load_scope(scope)
    if data.empty:
        st.info("Nothing to export for this scope yet.")
        return

    c1, c2 = st.columns(2)
    facilities = ["All facilities"] + sorted(data["facility"].unique())
    fac = c1.selectbox("Facility", facilities, key=f"exp_fac_{scope}")
    fys = ["All financial years"] + sorted(data["fy"].unique())
    fy = c2.selectbox("Financial year", fys, key=f"exp_fy_{scope}")

    view = data
    if fac != "All facilities":
        view = view[view["facility"] == fac]
    if fy != "All financial years":
        view = view[view["fy"] == fy]

    st.caption(f"{len(view)} entries selected for export.")
    st.dataframe(view[["facility", "period", "category", "quantity", "unit", "source", "reference"]],
                 use_container_width=True, hide_index=True)

    slug = f"ghg_scope{scope}_{fy.replace(' ', '_').replace('/', '-')}"
    d1, d2 = st.columns(2)
    d1.download_button(
        "Download Excel",
        data=to_excel(view, scope),
        file_name=f"{slug}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"dl_xlsx_{scope}",
    )
    d2.download_button(
        "Download PDF",
        data=to_pdf(view, scope, title=f"GHG Scope {scope} report: {fac}, {fy}"),
        file_name=f"{slug}.pdf",
        mime="application/pdf",
        key=f"dl_pdf_{scope}",
    )


def scope3_data() -> tuple[pd.DataFrame, int]:
    """Scope 3 register with category, activity, financial year and approved tCO2e per row.
    Returns (data, number of rows whose category is no longer in the list)."""
    data = load_scope(3)
    if data.empty:
        return data, 0
    info = {make_label(n, k): (n, k, a) for n, k, a in S3_OPTIONS}
    parts = [info.get(lbl) for lbl in data["category"]]
    data = data.assign(
        cat_name=[p[0] if p else None for p in parts],
        act_key=[p[1] if p else None for p in parts],
        act_cfg=[p[2] if p else None for p in parts],
    )
    unmapped = int(data["cat_name"].isna().sum())
    data = data[data["cat_name"].notna()].copy()
    data["tco2e"] = pd.Series(
        [tco2e(q, u, a) for q, u, a in zip(data["quantity"], data["unit"], data["act_cfg"])],
        index=data.index, dtype="float",
    )
    return data, unmapped


def scope3_matrix(calc: pd.DataFrame, col: str, col_label, title: str):
    """Categories down the side, periods (or years) across the top, tCO2e in each cell."""
    st.subheader(title)
    if calc.empty:
        st.info("No approved tCO₂e yet for this table.")
        return
    pv = calc.pivot_table(index="cat_name", columns=col, values="tco2e", aggfunc="sum")
    pv = pv.reindex(S3_CAT_NAMES)
    pv.columns = [col_label(c) for c in pv.columns]
    pv["Total"] = pv.sum(axis=1)
    pv.loc["Total"] = pv.sum(axis=0)
    pv = pv.round(2).reset_index().rename(columns={"cat_name": "Category"})
    st.dataframe(pv, use_container_width=True, hide_index=True)


def month_short(ym: str) -> str:
    return pd.Timestamp(ym + "-01").strftime("%b'%y")


def scope3_analytics(data: pd.DataFrame):
    if data.empty:
        st.info("No Scope 3 entries yet. Use Enter data or Upload.")
        return

    cat = st.selectbox("Category", S3_CAT_NAMES, key="s3_cat_an")
    sel = data[data["cat_name"] == cat]

    act_rows = []
    for key, a in S3_ACTS_BY_CAT[cat]:
        if a["unit"] == DIRECT_UNIT:
            fs = "reported value (no factor)"
        elif a.get("factor") is None:
            fs = "factor not set"
        else:
            fs = f"{a['factor']} {a.get('factor_unit') or ''}".strip()
        act_rows.append({"Activity": activity_name(key), "Unit": a["unit"], "Factor": fs})
    with st.expander("Activities in this category"):
        st.dataframe(pd.DataFrame(act_rows), use_container_width=True, hide_index=True)

    if sel.empty:
        st.info("No entries for this category yet.")
    else:
        calc = sel.dropna(subset=["tco2e"])
        not_calc = len(sel) - len(calc)
        if not_calc:
            st.warning(
                f"{not_calc} entries have no tCO₂e (factor not set, or unit does not match the activity). "
                "They are excluded from the totals."
            )

        m1, m2, m3 = st.columns(3)
        m1.metric("Total emissions (approved)", f"{calc['tco2e'].sum():,.2f} tCO₂e")
        m2.metric("Entries", f"{len(sel)}")
        m3.metric("Financial years covered", f"{sel['fy'].nunique()}")

        monthly = calc.groupby("period", as_index=False)["tco2e"].sum().sort_values("period")
        if not monthly.empty:
            fig = go.Figure(go.Bar(
                x=monthly["period"], y=monthly["tco2e"],
                marker_color="#2f5d5a", name="tCO2e",
            ))
            fig.update_layout(
                height=350, margin=dict(l=10, r=10, t=40, b=10),
                title=f"{cat}: tCO₂e by month",
                xaxis_title="Month", yaxis_title="tCO₂e",
            )
            st.plotly_chart(fig, use_container_width=True, key=f"s3_month_chart_{cat}")

        st.subheader("Month-wise")
        mt = sel.groupby("period").agg(
            tco2e=("tco2e", "sum"),
            entries=("quantity", "count"),
            not_calculated=("tco2e", lambda s: int(s.isna().sum())),
        ).reset_index().sort_values("period")
        mt.columns = ["Month", "tCO₂e (approved)", "Entries", "Not calculated"]
        st.dataframe(mt.round(2), use_container_width=True, hide_index=True)

        st.subheader("Year-wise (financial year, April to March)")
        yt = sel.groupby("fy").agg(
            tco2e=("tco2e", "sum"),
            entries=("quantity", "count"),
            not_calculated=("tco2e", lambda s: int(s.isna().sum())),
        ).reset_index().sort_values("fy")
        yt.columns = ["Financial year", "tCO₂e (approved)", "Entries", "Not calculated"]
        st.dataframe(yt.round(2), use_container_width=True, hide_index=True)

        st.subheader("Activity breakdown")
        ab = sel.groupby("act_key").agg(
            quantity=("quantity", "sum"),
            tco2e=("tco2e", "sum"),
            unit=("unit", "first"),
        ).reset_index()
        ab["Activity"] = ab["act_key"].map(activity_name)
        ab = ab[["Activity", "quantity", "unit", "tco2e"]]
        ab.columns = ["Activity", "Activity data", "Unit", "tCO₂e (approved)"]
        st.dataframe(ab.round(2), use_container_width=True, hide_index=True)

    calc_all = data.dropna(subset=["tco2e"])
    scope3_matrix(calc_all, "period", month_short, "Category by month: tCO₂e (approved)")
    scope3_matrix(calc_all, "fy", str, "Category by year: tCO₂e (approved), financial year")


def scope1_placeholder():
    st.subheader("Scope 1: direct emissions")
    st.info("Not set up yet. This section will hold the on-site fuel and process emission calculation.")
    st.markdown(
        "**Planned contents**\n"
        "- Fuel combustion on site (coal, coke, fuel oil, natural gas, diesel)\n"
        "- Process emissions from the furnaces\n"
        "- Gases: CO₂, CH₄, N₂O, with GWP values (AR5 or AR6, to be chosen)\n"
        "- Total in tCO₂e by month and financial year"
    )


def scope2_section():
    st.caption("Scope 2: purchased energy (electricity, steam, heating, cooling).")

    energy_entry_section()
    scope2_results()

    st.divider()
    st.header("Scope 2 register")
    tab_upload, tab_register, tab_export = st.tabs(
        ["Upload ERP / bills", "Register and summary", "Export Excel / PDF"]
    )
    with tab_upload:
        upload_section(2)
    with tab_register:
        register_section(2)
    with tab_export:
        export_section(2)


def scope3_section():
    st.caption(
        "Scope 3: value chain emissions. All 15 categories are optional. "
        "Totals use approved factors only. Entries without a factor are counted but not totalled."
    )
    data, unmapped = scope3_data()
    if unmapped:
        st.warning(
            f"{unmapped} older entries use category names that are no longer in the list. "
            "They are in the register but not in these totals. Re-enter them under the matching activity."
        )

    tab_analysis, tab_enter, tab_upload, tab_register, tab_export = st.tabs(
        ["Analytics by category", "Enter data", "Upload ERP / bills", "Register", "Export Excel / PDF"]
    )
    with tab_analysis:
        scope3_analytics(data)
    with tab_enter:
        scope3_entry_form()
    with tab_upload:
        upload_section(3)
    with tab_register:
        register_section(3)
    with tab_export:
        export_section(3)


def monthly_by_scope(s: pd.DataFrame) -> pd.Series:
    """Sum of tco2e per period, or an empty series if the frame has no calculated values."""
    if s.empty or "tco2e" not in s.columns:
        return pd.Series(dtype=float)
    return s.groupby("period")["tco2e"].sum()


def scope1_monthly() -> pd.Series:
    """Stationary combustion tCO2e per month, from the Scope 1 register."""
    from system.ghg.scope1 import load_fuels, stationary_rows
    conn = connect(DB)
    data = read_all(conn)
    conn.close()
    data = data[data["scope"] == 1].copy()
    if data.empty:
        return pd.Series(dtype=float)
    d = stationary_rows(data, load_fuels()).dropna(subset=["tco2e"])
    if d.empty:
        return pd.Series(dtype=float)
    return d.groupby("period")["tco2e"].sum()


def all_scopes_monthly() -> pd.DataFrame:
    """One row per month (YYYY-MM) with Scope 1, 2 and 3 tCO2e."""
    s1 = scope1_monthly()
    s2 = monthly_by_scope(load_scope(2))
    s3_data, _ = scope3_data()
    s3 = monthly_by_scope(s3_data)
    m = pd.concat(
        [s1.rename("Scope 1"), s2.rename("Scope 2"), s3.rename("Scope 3")], axis=1
    ).fillna(0.0)
    if m.empty:
        return pd.DataFrame(columns=["period", "year", "month", "Scope 1", "Scope 2", "Scope 3"])
    m = m.reset_index().rename(columns={"index": "period"})
    m["year"] = m["period"].str[:4].astype(int)
    m["month"] = m["period"].str[5:7].astype(int)
    return m


# def all_scopes_section():
#     st.caption(
#         "All scopes combined. Scope 2 uses the electricity, steam, heating and cooling registers with their factors. "
#         "Scope 3 uses approved factors only. Scope 1 is not calculated yet, so it shows 0."
#     )
#     SCOPE_COLORS = {
#         "Scope 1": "rgb(31, 119, 180)",
#         "Scope 2": "rgb(255, 127, 14)",
#         "Scope 3": "rgb(44, 160, 44)",
#     }

#     m = all_scopes_monthly()
#     if m.empty:
#         st.info("No Scope 2 or Scope 3 data yet. Enter data in the Scope 2 or Scope 3 tabs first.")
#         return

#     years = sorted(m["year"].unique())
#     year = st.selectbox("Year", years, index=len(years) - 1, key="all_year")

#     yr = m[m["year"] == year][["month", "Scope 1", "Scope 2", "Scope 3"]]
#     full = pd.DataFrame({"month": range(1, 13)}).merge(yr, on="month", how="left").fillna(0.0)
    
#     full["Month"] = [calendar.month_abbr[mo] for mo in full["month"]]
#     full["Total"] = full["Scope 1"] + full["Scope 2"] + full["Scope 3"]

#     year_total = float(full["Total"].sum())
#     months_with = full[full["Total"] > 0]
#     avg_total = float(months_with["Total"].mean()) if not months_with.empty else 0.0

#     m1, m2, m3 = st.columns(3)
#     m1.metric(f"{year} total", f"{year_total:,.2f} tCO₂e")
#     m2.metric("Average per month (months with data)", f"{avg_total:,.2f} tCO₂e")
#     m3.metric("Months with data", f"{len(months_with)} of 12")

#     fig = go.Figure()
#     for scope_name in ["Scope 1", "Scope 2", "Scope 3"]:
#         fig.add_trace(go.Bar(
#             x=full["Month"],
#             y=full[scope_name],
#             name=scope_name,
#             marker_color=SCOPE_COLORS[scope_name],
#         ))
#     fig.update_layout(
#         barmode="stack",
#         height=480,
#         margin=dict(l=10, r=10, t=70, b=90),
#         title=dict(text=f"Total tCO₂e by month, {year}", x=0, y=0.97),
#         xaxis_title="Month",
#         yaxis_title="tCO₂e",
#         legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="left", x=0, title_text=""),
#     )
#     st.plotly_chart(fig, use_container_width=True, key=f"all_stack_{year}")

#     st.subheader(f"{year}: month-wise emissions (tCO₂e)")
#     table = full[["Month", "Scope 1", "Scope 2", "Scope 3", "Total"]].copy()
#     avg_row = {
#         "Month": "Average",
#         "Scope 1": round(float(months_with["Scope 1"].mean()) if not months_with.empty else 0.0, 2),
#         "Scope 2": round(float(months_with["Scope 2"].mean()) if not months_with.empty else 0.0, 2),
#         "Scope 3": round(float(months_with["Scope 3"].mean()) if not months_with.empty else 0.0, 2),
#         "Total": round(avg_total, 2),
#     }
#     table = pd.concat([table.round(2), pd.DataFrame([avg_row])], ignore_index=True)
#     st.dataframe(table, use_container_width=True, hide_index=True)
#     st.caption("Average is taken over months that have data. Scope 1 stays 0 until it is calculated.")


def all_scopes_section():
    st.caption(
        "All scopes combined. Scope 1 covers stationary combustion. Scope 2 uses the electricity, "
        "steam, heating and cooling registers with their factors. Scope 3 uses approved factors only."
    )
    SCOPE_COLORS = {
        "Scope 1": "rgb(31, 119, 180)",
        "Scope 2": "rgb(255, 127, 14)",
        "Scope 3": "rgb(44, 160, 44)",
    }

    m = all_scopes_monthly()
    if m.empty:
        st.info("No Scope 1, 2 or 3 data yet. Enter data in the Scope tabs first.")
        return

    years = list(range(2024, 2031))
    default_year = datetime.now().year
    year = st.selectbox(
        "Year",
        years,
        index=years.index(default_year) if default_year in years else len(years) - 1,
        key="all_year",
    )

    yr = m[m["year"] == year][["month", "Scope 1", "Scope 2", "Scope 3"]]
    full = pd.DataFrame({"month": range(1, 13)}).merge(yr, on="month", how="left").fillna(0.0)
    full["Month"] = [calendar.month_abbr[mo] for mo in full["month"]]
    full["Total"] = full["Scope 1"] + full["Scope 2"] + full["Scope 3"]

    year_total = float(full["Total"].sum())
    months_with = full[full["Total"] > 0]
    avg_total = float(months_with["Total"].mean()) if not months_with.empty else 0.0

    m1, m2, m3 = st.columns(3)
    m1.metric(f"{year} total", f"{year_total:,.2f} tCO₂e")
    m2.metric("Average per month (months with data)", f"{avg_total:,.2f} tCO₂e")
    m3.metric("Months with data", f"{len(months_with)} of 12")

    # 1. Stacked bar chart by month
    fig = go.Figure()
    for scope_name in ["Scope 1", "Scope 2", "Scope 3"]:
        fig.add_trace(go.Bar(
            x=full["Month"],
            y=full[scope_name],
            name=scope_name,
            marker_color=SCOPE_COLORS[scope_name],
        ))
    fig.update_layout(
        barmode="stack",
        height=480,
        margin=dict(l=10, r=10, t=70, b=90),
        title=dict(text=f"Total tCO₂e by month, {year}", x=0, y=0.97),
        xaxis_title="Month",
        yaxis_title="tCO₂e",
        legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="left", x=0, title_text=""),
    )
    st.plotly_chart(fig, use_container_width=True, key=f"all_stack_{year}")

    # 2. Pie chart: share of the year's total by scope, below the stacked chart
    totals = {s: float(full[s].sum()) for s in ["Scope 1", "Scope 2", "Scope 3"]}
    st.subheader(f"{year}: share of total tCO₂e by scope")
    if year_total > 0:
        pie = go.Figure(go.Pie(
            labels=list(totals.keys()),
            values=list(totals.values()),
            marker=dict(colors=[SCOPE_COLORS[s] for s in totals]),
            texttemplate="%{label}<br>%{value:,.2f} tCO₂e<br>%{percent}",
            textposition="outside",
            hovertemplate="%{label}<br>%{value:,.2f} tCO₂e (%{percent})<extra></extra>",
            sort=False,
        ))
        pie.update_layout(
            height=420,
            margin=dict(l=10, r=10, t=30, b=10),
            showlegend=True,
            legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="left", x=0),
        )
        st.plotly_chart(pie, use_container_width=True, key=f"all_pie_{year}")

        breakdown = pd.DataFrame([
            {
                "Scope": s,
                "tCO₂e": round(totals[s], 2),
                "Share (%)": round(100 * totals[s] / year_total, 1),
            }
            for s in totals
        ])
        st.dataframe(breakdown, use_container_width=True, hide_index=True)
    else:
        st.info(f"No emissions recorded for {year}, so the pie chart is empty.")

    # 3. Month-wise table
    st.subheader(f"{year}: month-wise emissions (tCO₂e)")
    table = full[["Month", "Scope 1", "Scope 2", "Scope 3", "Total"]].copy()
    avg_row = {
        "Month": "Average",
        "Scope 1": round(float(months_with["Scope 1"].mean()) if not months_with.empty else 0.0, 2),
        "Scope 2": round(float(months_with["Scope 2"].mean()) if not months_with.empty else 0.0, 2),
        "Scope 3": round(float(months_with["Scope 3"].mean()) if not months_with.empty else 0.0, 2),
        "Total": round(avg_total, 2),
    }
    total_row = {
        "Month": "Total",
        "Scope 1": round(float(full["Scope 1"].sum()), 2),
        "Scope 2": round(float(full["Scope 2"].sum()), 2),
        "Scope 3": round(float(full["Scope 3"].sum()), 2),
        "Total": round(year_total, 2),
    }
    table = pd.concat(
        [table.round(2), pd.DataFrame([avg_row, total_row])],
        ignore_index=True,
    )
    st.dataframe(table, use_container_width=True, hide_index=True)
    st.caption("Average is taken over months that have data. Total is the sum of all 12 months.")




def render_ghg():
    """Green House Gas view: All scopes, or one scope at a time."""
    scope = st.selectbox(
        "Scope",
        ["All scopes", "Scope 1", "Scope 2", "Scope 3"],
        index=0,
        key="ghg_scope",
    )

    if scope == "All scopes":
        all_scopes_section()
    elif scope == "Scope 1":
        render_scope1()
    elif scope == "Scope 2":
        scope2_section()
    else:
        scope3_section()