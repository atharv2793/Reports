import pandas as pd
import streamlit as st

from system.compliance.custom_limits import (
    BASIS_OPTIONS, COLUMNS, PREFIX, delete_industry, list_industry_files,
    load_industry_rows, replace_industry, save_processes, slugify,
)

PENDING = "pending_processes"


def parse_num(text):
    """Blank means no limit. Returns float or None. Raises ValueError for bad input."""
    t = str(text or "").strip().replace(",", "")
    if t == "":
        return None
    try:
        v = float(t)
    except ValueError:
        raise ValueError(f"'{text}' is not a number. Enter a value such as 150, or leave it blank.")
    if v <= 0:
        raise ValueError("Limits must be greater than zero.")
    return v


def show_flash():
    msg = st.session_state.pop("lm_flash", None)
    if msg:
        st.success(msg)


def render_limits_manager():
    st.caption(
        "Use this page for industries or processes that are not in the built-in standards. "
        "Enter the limits exactly as stated in the plant's consent or the applicable notification. "
        "The system does not check these values against any standard. You are responsible for them."
    )
    show_flash()

    mode = st.radio(
        "What do you want to do?",
        ["Add new limits", "Edit existing limits"],
        horizontal=True, key="lm_mode",
    )
    if mode == "Add new limits":
        render_add()
    else:
        render_edit()


# ------------------------------------------------------------------ add (multi-process)

def render_add():
    # Reset the industry and contact fields after a successful save.
    # This runs before the widgets are created, so Streamlit accepts the change.
    if st.session_state.pop("a_reset", False):
        st.session_state["a_ind"] = ""
        st.session_state["a_by"] = ""
    st.session_state.setdefault(PENDING, [])
    pending = st.session_state[PENDING]

    with st.container(border=True):
        c1, c2 = st.columns(2)
        industry = c1.text_input("Industry or factory name",
                                 placeholder="e.g. Automobile plant, Unit 2", key="a_ind")
        entered_by = c2.text_input("Entered by", key="a_by")

        files = list_industry_files()
        if industry.strip():
            if f"{PREFIX}{slugify(industry)}" in files:
                st.info(
                    f"'{industry.strip()}' already exists. The processes below will be added to it. "
                    "A process name that already exists for this industry will be rejected."
                )
            else:
                st.caption(f"'{industry.strip()}' is a new industry. It will be created on save.")

    # ---- add one process to the list
    st.markdown("**Add a process**")
    form_error = None
    with st.form("a_proc_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        process = c1.text_input("Process name", placeholder="e.g. Paint shop stack")
        basis = c2.selectbox("Averaging basis of these limits", BASIS_OPTIONS)

        c3, c4, c5 = st.columns(3)
        pm = c3.text_input("PM limit (mg/Nm³)", placeholder="blank if none")
        so2 = c4.text_input("SO₂ limit (mg/Nm³)", placeholder="blank if none")
        nox = c5.text_input("NOx limit (mg/Nm³)", placeholder="blank if none")

        source = st.text_input("Source of the limits (required)",
                               placeholder="e.g. SPCB consent no. XYZ, condition 4.2")
        notes = st.text_input("Notes (optional)")
        add = st.form_submit_button("Add process to list")

    if add:
        try:
            name = process.strip()
            if not name:
                raise ValueError("Enter the process name.")
            if name.lower() in [p["Process"].lower() for p in pending]:
                raise ValueError(f"'{name}' is already in the list below.")
            limits = {"PM": parse_num(pm), "SO2": parse_num(so2), "NOx": parse_num(nox)}
            if all(v is None for v in limits.values()):
                raise ValueError("Enter at least one limit (PM, SO₂ or NOx).")
            if not source.strip():
                raise ValueError("Enter the source of the limits (consent number or notification).")
            pending.append({
                "Process": name, "PM": limits["PM"], "SO2": limits["SO2"], "NOx": limits["NOx"],
                "Averaging": basis, "Source": source.strip(), "Notes": notes.strip(),
            })
            st.success(f"Added '{name}' to the list.")
        except ValueError as e:
            form_error = str(e)
    if form_error:
        st.error(form_error)

    # ---- list of processes waiting to be saved
    st.markdown(f"**Processes to save for this industry ({len(pending)})**")
    if pending:
        st.dataframe(pd.DataFrame(pending, columns=COLUMNS),
                     use_container_width=True, hide_index=True)

        r1, r2, r3 = st.columns([3, 1, 1])
        names = [p["Process"] for p in pending]
        to_remove = r1.selectbox("Remove a process from the list", names, key="a_remove_pick")
        if r2.button("Remove", key="a_remove_btn"):
            st.session_state[PENDING] = [p for p in pending if p["Process"] != to_remove]
            st.rerun()
        if r3.button("Clear list", key="a_clear_btn"):
            st.session_state[PENDING] = []
            st.rerun()
    else:
        st.info("No processes in the list yet. Add one above, then add the next.")

    # ---- save everything in one step
    if st.button("Save industry and all processes", type="primary",
                 disabled=not pending, key="a_save_all"):
        try:
            if not industry.strip():
                raise ValueError("Enter the industry or factory name first.")
            _, n = save_processes(industry, entered_by, pending)
            st.session_state[PENDING] = []
            st.session_state["a_reset"] = True
            st.session_state["lm_flash"] = (
                f"Saved {n} process(es) under '{industry.strip()}'. "
                "The form is ready for the next industry."
            )
            st.rerun()
        except ValueError as e:
            st.error(str(e))


# ------------------------------------------------------------------ edit

def render_edit():
    files = list_industry_files()
    if not files:
        st.info("No operator-defined industries yet. Choose 'Add new limits' first.")
        return

    stem = st.selectbox("Industry", list(files.keys()),
                        format_func=lambda s: files[s], key="e_industry")
    rows = load_industry_rows(stem)
    if not rows:
        st.info("This industry has no processes.")
        return

    with st.expander(f"All processes in {files[stem]} ({len(rows)})", expanded=True):
        st.dataframe(pd.DataFrame(rows, columns=COLUMNS),
                     use_container_width=True, hide_index=True)

    names = [r["Process"] for r in rows]
    idx = st.selectbox("Process to edit", range(len(rows)),
                       format_func=lambda i: names[i], key=f"e_proc_{stem}")
    cur = rows[idx]
    k = f"{stem}_{idx}"

    with st.container(border=True):
        st.markdown(f"**Editing:** {files[stem]} → {cur['Process']}")
        c1, c2 = st.columns(2)
        process = c1.text_input("Process name", value=cur["Process"], key=f"e_name_{k}")
        basis_default = cur["Averaging"] if cur["Averaging"] in BASIS_OPTIONS else BASIS_OPTIONS[0]
        basis = c2.selectbox("Averaging basis of these limits", BASIS_OPTIONS,
                             index=BASIS_OPTIONS.index(basis_default), key=f"e_basis_{k}")

        c3, c4, c5 = st.columns(3)
        pm = c3.text_input("PM limit (mg/Nm³)", value=_show(cur["PM"]), key=f"e_pm_{k}")
        so2 = c4.text_input("SO₂ limit (mg/Nm³)", value=_show(cur["SO2"]), key=f"e_so2_{k}")
        nox = c5.text_input("NOx limit (mg/Nm³)", value=_show(cur["NOx"]), key=f"e_nox_{k}")

        source = st.text_input("Source of the limits (required)", value=cur["Source"],
                               key=f"e_src_{k}")
        entered_by = st.text_input("Entered by", key=f"e_by_{k}")

        b1, b2 = st.columns(2)
        if b1.button("Save changes", type="primary", key=f"e_save_{k}"):
            try:
                new_rows = [dict(r) for r in rows]
                new_rows[idx] = {
                    "Process": process,
                    "PM": parse_num(pm),
                    "SO2": parse_num(so2),
                    "NOx": parse_num(nox),
                    "Averaging": basis,
                    "Source": source,
                    "Notes": cur.get("Notes", ""),
                }
                replace_industry(stem, new_rows, entered_by)
                st.session_state["lm_flash"] = f"Saved changes to '{process.strip()}'."
                st.rerun()
            except ValueError as e:
                st.error(str(e))

        if b2.button("Delete this process", key=f"e_delp_{k}"):
            if len(rows) == 1:
                st.error("This is the only process. Use 'Delete whole industry' below instead.")
            else:
                try:
                    remaining = [dict(r) for i, r in enumerate(rows) if i != idx]
                    replace_industry(stem, remaining, entered_by)
                    st.session_state["lm_flash"] = f"Deleted process '{cur['Process']}'."
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    st.caption("To add processes to this industry, switch to 'Add new limits', enter the same "
               "industry name, and add the new processes to the list.")

    st.divider()
    st.markdown("**Delete whole industry**")
    confirm = st.checkbox(f"I confirm I want to delete '{files[stem]}' and all its processes",
                          key=f"e_conf_{stem}")
    if st.button("Delete whole industry", disabled=not confirm, key=f"e_delind_{stem}"):
        delete_industry(stem)
        st.session_state["lm_flash"] = f"Deleted '{files[stem]}'."
        st.rerun()


def _show(v):
    return "" if v is None else (str(int(v)) if float(v).is_integer() else str(v))