import calendar
from datetime import datetime

import pandas as pd
import streamlit as st
import yaml

from system.ghg.importer import SOURCES, validate
from system.ghg.scope1 import (
    CATEGORY_LIST,
    STATIONARY,
    fuel_label,
    fuel_tco2e,
    load_fuels,
    stationary_rows,
)
from system.ghg.storage import DEFAULT_FACILITY, connect, existing_keys, insert_rows, read_all

DB = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["database"]["path"]
YEARS = list(range(2024, 2031))
FUELS = load_fuels()
FUEL_NAMES = list(FUELS.keys())

PLANNED = {
    "Process emissions": (
        "- Chemical reactions and calcination (for example, limestone and carbonate use)\n"
        "- Venting and flaring\n"
        "- Enclosed vents use CEMS. Open process sources use mass-balance or activity logs."
    ),
    "Mobile combustion": (
        "- Company-owned trucks, forklifts, and fleet vehicles\n"
        "- Fuel logs, fuel-card records, or GPS mileage\n"
        "- Diesel and petrol converted to tCO₂e"
    ),
    "Fugitive emissions": (
        "- Refrigerant leaks from HVAC and chillers\n"
        "- Methane leaks from valves and pipes\n"
        "- SF₆ from switchgear, with leak and refill logs"
    ),
}


def load_stationary() -> pd.DataFrame:
    conn = connect(DB)
    data = read_all(conn)
    conn.close()
    data = data[data["scope"] == 1].copy()
    if data.empty:
        return data
    d = stationary_rows(data, FUELS)
    d["year"] = d["period"].str[:4].astype(int)
    d["month"] = d["period"].str[5:7].astype(int)
    return d


def stationary_entry():
    st.subheader("Record stationary combustion")
    st.caption(
        "Enter the fuel as billed or issued from stores. The unit is fixed by the fuel. "
        "The app calculates kg CO₂e from the factor and converts it to tCO₂e."
    )

    c1, c2, c3 = st.columns(3)
    facility = c1.text_input("Facility", value=DEFAULT_FACILITY, key="s1_fac")
    year = c2.selectbox("Year", YEARS, index=YEARS.index(datetime.now().year)
                        if datetime.now().year in YEARS else len(YEARS) - 1, key="s1_year")
    month = c3.selectbox(
        "Month", list(range(1, 13)),
        index=datetime.now().month - 1,
        format_func=lambda m: calendar.month_name[m],
        key="s1_month",
    )

    c4, c5 = st.columns(2)
    fuel = c4.selectbox("Fuel", FUEL_NAMES, key="s1_fuel")
    cfg = FUELS[fuel]
    unit = cfg["unit"]
    qty = c5.number_input(
        f"Fuel consumed ({unit})", min_value=0.0, step=1.0, format="%.2f",
        key=f"s1_qty_{fuel}",
    )

    factor = cfg.get("factor_kg_co2e_per_unit")
    tco = fuel_tco2e(qty, unit, cfg)
    m1, m2, m3 = st.columns(3)
    m1.metric("Billing unit", unit)
    m2.metric("Factor", f"{factor} kg CO₂e per {unit}" if factor is not None else "not set")
    m3.metric("Emissions", f"{tco:,.3f} tCO₂e" if tco is not None else "factor not set")
    if factor is None:
        st.warning(f"No factor for {fuel} in config/scope1_factors.yaml. You can still save the entry.")

    c6, c7 = st.columns(2)
    source = c6.selectbox("Source", SOURCES, key="s1_source")
    reference = c7.text_input("Reference (bill no. or ERP doc no.)", key="s1_ref")

    if st.button("Save entry", key="s1_save"):
        if not reference.strip():
            st.error("Reference is required (bill number or ERP document number). Nothing was saved.")
            return

        period = f"{year}-{month:02d}"
        category = fuel_label(fuel)
        row = pd.DataFrame([{
            "facility": facility, "period": period, "scope": 1, "category": category,
            "quantity": qty, "unit": unit, "source": source, "reference": reference.strip(),
        }])
        clean, errors = validate(row)
        if errors:
            for e in errors:
                st.error(e)
            return

        conn = connect(DB)
        key = (str(clean.loc[0, "facility"]), period, 1, category, reference.strip())
        if key in existing_keys(conn):
            st.warning("This entry already exists (same facility, period, fuel and reference). Not saved.")
        else:
            insert_rows(conn, clean)
            tco_text = f"{tco:,.3f} tCO₂e" if tco is not None else "no tCO₂e (factor not set)"
            st.success(
                f"Saved {qty:,.2f} {unit} of {fuel} for {facility}, "
                f"{calendar.month_name[month]} {year}. Emissions: {tco_text}."
            )
        conn.close()


def stationary_results():
    st.subheader("Results by year and month")
    d = load_stationary()
    if d.empty:
        st.info("No stationary combustion entries yet. Record a fuel above.")
        return

    years = sorted(d["year"].unique())
    sel = st.selectbox("Results for year", years, index=len(years) - 1, key="s1_res_year")
    dy = d[d["year"] == sel].copy()
    if dy.empty:
        st.info(f"No stationary combustion entries for {sel}.")
        return

    missing = int(dy["tco2e"].isna().sum())
    if missing:
        st.warning(
            f"{missing} entries for {sel} have no tCO₂e (factor not set, or unit does not match the fuel). "
            "They are excluded from the table."
        )

    st.metric(f"{sel} total stationary combustion", f"{dy['tco2e'].sum():,.3f} tCO₂e")

    pv = dy.pivot_table(index="month", columns="fuel", values="tco2e", aggfunc="sum")
    pv = pv.reindex(range(1, 13)).fillna(0.0)
    pv = pv[pv.sum(axis=1) > 0]
    if pv.empty:
        st.info("No calculated values for this year yet.")
    else:
        pv["Total"] = pv.sum(axis=1)
        pv.index = [calendar.month_name[m] for m in pv.index]
        pv.index.name = "Month"
        pv.loc["Total"] = pv.sum()
        st.dataframe(pv.round(3).reset_index(), use_container_width=True, hide_index=True)

    st.subheader("Register (stationary combustion)")
    show = dy[["period", "fuel", "quantity", "unit", "tco2e", "source", "reference"]].rename(columns={
        "period": "Period", "fuel": "Fuel", "quantity": "Quantity", "unit": "Unit",
        "tco2e": "tCO₂e", "source": "Source", "reference": "Reference",
    })
    st.dataframe(show.sort_values("Period"), use_container_width=True, hide_index=True)


def placeholder(category: str):
    st.info(f"{category} is not set up yet. It will follow the same pattern as stationary combustion.")
    st.markdown("**Planned contents**\n" + PLANNED[category])


def render_scope1():
    """Scope 1 view: category dropdown, then the section for that category."""
    st.caption("Scope 1: direct emissions from sources the company owns or controls.")
    category = st.selectbox("Scope 1 category", CATEGORY_LIST, index=0, key="s1_category")

    if category == STATIONARY:
        stationary_entry()
        stationary_results()
    else:
        placeholder(category)