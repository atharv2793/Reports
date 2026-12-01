import calendar
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml

from system.ghg.calc import electricity_tco2e, financial_year, load_factors, to_mwh
from system.ghg.export import summarise, to_excel, to_pdf
from system.ghg.importer import SOURCES, TEMPLATE_CSV, UNITS, read_upload, validate
from system.ghg.scope3 import (
    DIRECT_UNIT,
    activity_name,
    activity_options,
    has_approved,
    load_scope3,
    make_label,
    tco2e,
)
from system.ghg.storage import DEFAULT_FACILITY, connect, existing_keys, insert_rows, read_all

DB = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["database"]["path"]

# Scope 3: one stored category value per activity, e.g. "4. Upstream ... | road_freight_hgv"
SCOPE3_CATS = load_scope3()
S3_OPTIONS = activity_options(SCOPE3_CATS)
S3_LABEL_ACT = {make_label(n, k): a for n, k, a in S3_OPTIONS}
S3_CAT_NAMES = list(dict.fromkeys(n for n, _, _ in S3_OPTIONS))
S3_ACTS_BY_CAT = {}
for _n, _k, _a in S3_OPTIONS:
    S3_ACTS_BY_CAT.setdefault(_n, []).append((_k, _a))

CATEGORIES = {
    1: ["Coal", "Coke", "Fuel oil", "Natural gas", "Diesel (DG sets)", "Other fuel"],
    2: ["Electricity purchased"],
    3: list(S3_LABEL_ACT.keys()),
}
DEFAULT_UNIT = {2: "kWh"}

ELECTRICITY_EF = 0.716  # tCO2e per MWh, grid electricity
ENERGY_TYPES = ["Purchased electricity", "Purchased steam", "Purchased heating", "Purchased cooling"]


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
        factors = load_factors()
        data["tco2e"] = [
            electricity_tco2e(q, u, int(p[:4]), factors)
            for q, u, p in zip(data["quantity"], data["unit"], data["period"])
        ]
    return data


def enter_form(scope: int):
    with st.form(f"ghg_entry_{scope}", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        facility = c1.text_input("Facility", value=DEFAULT_FACILITY)
        period = c2.text_input("Period (YYYY-MM)", value=datetime.now().strftime("%Y-%m"))
        category = c3.selectbox("Category", CATEGORIES[scope])
        c4, c5 = st.columns(2)
        qty = c4.number_input("Quantity", min_value=0.0, step=1.0, format="%.2f")
        unit = c5.selectbox("Unit", UNITS, index=UNITS.index(DEFAULT_UNIT.get(scope, "t")))
        c6, c7 = st.columns(2)
        source = c6.selectbox("Source", SOURCES)
        reference = c7.text_input("Reference (bill no. or ERP doc no.)")
        submitted = st.form_submit_button("Save entry")

    if submitted:
        row = pd.DataFrame([{
            "facility": facility, "period": period, "scope": scope, "category": category,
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
            st.success(f"Saved {qty:,.2f} {unit} of {category} for {clean.loc[0, 'facility']}, {period}.")
        conn.close()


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
                f"{missing} entries have no tCO2e. Check the unit (kWh or MWh) and add the "
                "grid factor for those years in config/ghg_factors.yaml."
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


def scope3_analytics():
    data = load_scope(3)
    if data.empty:
        st.info("No Scope 3 entries yet. Use Enter data or Upload.")
        return

    data["act"] = data["category"].map(S3_LABEL_ACT)
    unmapped = int(data["act"].isna().sum())
    if unmapped:
        st.warning(
            f"{unmapped} older entries use category names that are no longer in the list. "
            "They are in the register but not in these totals. Re-enter them under the matching activity."
        )
    data = data[data["act"].notna()].copy()
    if data.empty:
        st.info("No Scope 3 entries match the current activity list.")
        return

    data["approved"] = pd.Series(
        [tco2e(q, u, a, "approved") for q, u, a in zip(data["quantity"], data["unit"], data["act"])],
        index=data.index, dtype="float",
    )
    data["indicative"] = pd.Series(
        [tco2e(q, u, a, "indicative") for q, u, a in zip(data["quantity"], data["unit"], data["act"])],
        index=data.index, dtype="float",
    )

    c1, c2 = st.columns(2)
    cat_name = c1.selectbox("Category", S3_CAT_NAMES, key="s3_cat_an")
    acts = S3_ACTS_BY_CAT[cat_name]
    act_map = dict(acts)
    key = c2.selectbox(
        "Activity",
        [k for k, _ in acts],
        format_func=lambda k: f"{activity_name(k)} ({act_map[k]['unit']})",
        key=f"s3_act_an_{cat_name}",
    )
    label = make_label(cat_name, key)
    act = act_map[key]

    sel = data[data["category"] == label]
    fys = ["All financial years"] + sorted(sel["fy"].unique()) if not sel.empty else ["All financial years"]
    fy = st.selectbox("Financial year", fys, key="s3_fy_an")
    if fy != "All financial years" and not sel.empty:
        sel = sel[sel["fy"] == fy]
    if sel.empty:
        st.info("No entries for this activity and financial year.")
        return

    approved_ok = has_approved(act)
    indicative_ok = sel["indicative"].notna().any()
    if act["unit"] == DIRECT_UNIT:
        factor_text = "reported value (no factor)"
    else:
        factor_text = act.get("factor") if act.get("factor") is not None else "not set"
    st.caption(f"Activity unit: {act['unit']}. Factor: {factor_text} {act.get('factor_unit') or ''}.")
    if not approved_ok:
        st.warning(
            "No approved factor is set for this activity. The indicative figure is shown for reference only "
            "and must not be reported. Enter the approved factor in config/scope3_factors.yaml."
        )

    m1, m2, m3 = st.columns(3)
    if approved_ok:
        m1.metric("Emissions (approved)", f"{sel['approved'].sum():,.2f} tCO₂e")
    else:
        m1.metric("Emissions (approved)", "not set")
    if indicative_ok:
        m2.metric("Indicative (not for reporting)", f"{sel['indicative'].sum():,.2f} tCO₂e")
    else:
        m2.metric("Indicative (not for reporting)", "no value")
    m3.metric("Activity data", f"{sel['quantity'].sum():,.2f} {act['unit']}")

    col = "approved" if approved_ok else "indicative"
    monthly = sel.dropna(subset=[col]).groupby("period", as_index=False)[col].sum().sort_values("period")
    if not monthly.empty:
        title = (f"{activity_name(key)}: approved tCO₂e by month" if approved_ok
                 else f"{activity_name(key)}: INDICATIVE tCO₂e by month, not for reporting")
        fig = go.Figure(go.Bar(
            x=monthly["period"], y=monthly[col],
            marker_color="#2f5d5a" if approved_ok else "#9e9e9e", name="tCO2e",
        ))
        fig.update_layout(height=350, margin=dict(l=10, r=10, t=40, b=10),
                          title=title, xaxis_title="Month", yaxis_title="tCO2e")
        st.plotly_chart(fig, use_container_width=True, key="s3_monthly_chart")

    st.subheader("Entries for this activity")
    table = sel[["period", "facility", "quantity", "unit", "approved", "indicative", "reference"]].rename(columns={
        "period": "Period", "facility": "Facility", "quantity": "Activity",
        "unit": "Unit", "approved": "tCO2e (approved)",
        "indicative": "tCO2e (indicative)", "reference": "Reference",
    })
    st.dataframe(table.sort_values("Period"), use_container_width=True, hide_index=True)

    st.subheader("All categories (approved factors only)")
    allv = data if fy == "All financial years" else data[data["fy"] == fy]
    approved_rows = allv.dropna(subset=["approved"])
    if approved_rows.empty:
        st.info("No approved factors are set yet, so there are no approved totals to show.")
    else:
        summ = approved_rows.groupby("category", as_index=False)["approved"].sum()
        summ.columns = ["Category | activity", "tCO2e (approved)"]
        st.dataframe(summ.round(2), use_container_width=True, hide_index=True)


def electricity_by_month() -> pd.DataFrame:
    """Scope 2 electricity from the register, summed to MWh per year and month."""
    conn = connect(DB)
    data = read_all(conn)
    conn.close()
    data = data[(data["scope"] == 2) & (data["category"] == "Electricity purchased")].copy()
    if data.empty:
        return pd.DataFrame(columns=["year", "month", "mwh"])
    data["mwh"] = [to_mwh(q, u) or 0.0 for q, u in zip(data["quantity"], data["unit"])]
    data["year"] = data["period"].str[:4].astype(int)
    data["month"] = data["period"].str[5:7].astype(int)
    return data.groupby(["year", "month"], as_index=False)["mwh"].sum()


def electricity_calculator():
    monthly = electricity_by_month()
    years = sorted(monthly["year"].unique()) or [datetime.now().year]

    c1, c2 = st.columns(2)
    year = c1.selectbox("Year", years, index=len(years) - 1, key="calc_year")
    month = c2.selectbox(
        "Month",
        list(range(1, 13)),
        index=datetime.now().month - 1,
        format_func=lambda m: calendar.month_name[m],
        key="calc_month",
    )

    match = monthly[(monthly["year"] == year) & (monthly["month"] == month)]
    register_mwh = float(match["mwh"].sum()) if not match.empty else 0.0

    kwh = st.number_input(
        "Electricity consumed (kWh)",
        min_value=0.0,
        value=round(register_mwh * 1000, 1),
        step=100.0,
        format="%.1f",
        key=f"calc_kwh_{year}_{month}",
    )
    if register_mwh > 0:
        st.caption("Pre-filled from register entries for this month. You can change it.")
    else:
        st.caption("No register entries for this month. Enter the consumption manually.")

    mwh = kwh / 1000
    tco2e_val = mwh * ELECTRICITY_EF
    m1, m2, m3 = st.columns(3)
    m1.metric("Electricity consumed", f"{kwh:,.1f} kWh")
    m2.metric("Electricity consumed", f"{mwh:,.3f} MWh")
    m3.metric("Scope 2 emissions", f"{tco2e_val:,.2f} tCO₂e")
    st.caption(f"{calendar.month_name[month]} {year}. Emission factor: {ELECTRICITY_EF} tCO₂e/MWh.")

    st.subheader(f"{year}: month by month")
    yr = monthly[monthly["year"] == year].copy()
    if yr.empty:
        st.info(f"No electricity entries for {year}.")
        return

    yr["Month"] = yr["month"].apply(lambda m: calendar.month_name[m])
    yr["Electricity (MWh)"] = yr["mwh"].round(3)
    yr["Scope 2 (tCO₂e)"] = (yr["mwh"] * ELECTRICITY_EF).round(2)
    st.dataframe(
        yr[["Month", "Electricity (MWh)", "Scope 2 (tCO₂e)"]],
        use_container_width=True, hide_index=True,
    )
    st.metric(
        f"{year} total",
        f"{yr['Scope 2 (tCO₂e)'].sum():,.2f} tCO₂e",
        f"{yr['Electricity (MWh)'].sum():,.3f} MWh",
    )


def calculator():
    st.subheader("Emissions calculator")
    tab_elec, tab_steam, tab_heat, tab_cool = st.tabs(ENERGY_TYPES)
    with tab_elec:
        electricity_calculator()
    with tab_steam:
        st.info("Purchased steam is not set up yet. It needs its own emission factor.")
    with tab_heat:
        st.info("Purchased heating is not set up yet. It needs its own emission factor.")
    with tab_cool:
        st.info("Purchased cooling is not set up yet. It needs its own emission factor.")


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
    st.caption("Scope 2: purchased energy.")
    calculator()

    st.divider()
    st.header("Scope 2 register")
    tab_enter, tab_upload, tab_register, tab_export = st.tabs(
        ["Enter data", "Upload ERP / bills", "Register and summary", "Export Excel / PDF"]
    )
    with tab_enter:
        enter_form(2)
    with tab_upload:
        upload_section(2)
    with tab_register:
        register_section(2)
    with tab_export:
        export_section(2)


def scope3_section():
    st.caption(
        "Scope 3: value chain emissions. All 15 categories are optional. "
        "Totals use approved factors only. Indicative values are for reference and must not be reported."
    )
    tab_analysis, tab_enter, tab_upload, tab_register, tab_export = st.tabs(
        ["Analytics by activity", "Enter data", "Upload ERP / bills", "Register", "Export Excel / PDF"]
    )
    with tab_analysis:
        scope3_analytics()
    with tab_enter:
        scope3_entry_form()
    with tab_upload:
        upload_section(3)
    with tab_register:
        register_section(3)
    with tab_export:
        export_section(3)


def render_ghg():
    """Green House Gas view: scope dropdown with Scope 1, 2 and 3."""
    scope = st.selectbox(
        "Scope",
        ["Scope 1", "Scope 2", "Scope 3"],
        index=1,  # Scope 2 is the default because it is the one built so far
        key="ghg_scope",
    )

    if scope == "Scope 1":
        scope1_placeholder()
    elif scope == "Scope 2":
        scope2_section()
    else:
        scope3_section()