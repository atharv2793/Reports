import io
from datetime import datetime

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from system.ghg.calc import to_mwh


def prepare(df: pd.DataFrame, scope: int) -> pd.DataFrame:
    """Add MWh for Scope 2 so the export can total it. df must already have 'fy' and 'tco2e'."""
    if scope == 2 and not df.empty:
        df = df.assign(mwh=[to_mwh(q, u) for q, u in zip(df["quantity"], df["unit"])])
    return df


def summarise(df: pd.DataFrame, scope: int) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    if scope == 2:
        s = df.groupby(["facility", "fy"], as_index=False).agg(
            mwh=("mwh", "sum"), tco2e=("tco2e", "sum")
        )
        s.columns = ["Facility", "Financial year", "Electricity (MWh)", "Scope 2 (tCO2e)"]
    else:
        s = df.groupby(["facility", "fy", "category", "unit"], as_index=False)["quantity"].sum()
        s.columns = ["Facility", "Financial year", "Category", "Unit", "Quantity"]
    return s.round(2)


def entries(df: pd.DataFrame, scope: int) -> pd.DataFrame:
    cols = ["facility", "period", "fy", "category", "quantity", "unit", "source", "reference"]
    names = ["Facility", "Period", "Financial year", "Category", "Quantity", "Unit", "Source", "Reference"]
    out = df[cols].copy()
    if scope == 2:
        out["mwh"] = df["mwh"]
        out["tco2e"] = df["tco2e"]
        names += ["MWh", "Scope 2 (tCO2e)"]
    out.columns = names
    return out.round(2)


def to_excel(df: pd.DataFrame, scope: int) -> bytes:
    df = prepare(df, scope)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        summarise(df, scope).to_excel(xw, sheet_name="Summary", index=False)
        entries(df, scope).to_excel(xw, sheet_name="Entries", index=False)
    return buf.getvalue()


def _table(frame: pd.DataFrame) -> Table:
    header = [str(c) for c in frame.columns]
    body = []
    for row in frame.itertuples(index=False):
        cells = []
        for v in row:
            if pd.isna(v):
                cells.append("")
            elif isinstance(v, float):
                cells.append(f"{v:,.2f}")
            else:
                cells.append(str(v))
        body.append(cells)
    t = Table([header] + body, repeatRows=1)
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f5d5a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f6f5")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def to_pdf(df: pd.DataFrame, scope: int, title: str) -> bytes:
    df = prepare(df, scope)
    styles = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4),
        leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28,
        title=title,
    )
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph(f"Generated {datetime.now():%d %b %Y %H:%M} | {len(df)} entries", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Summary", styles["Heading2"]),
    ]
    summ = summarise(df, scope)
    if summ.empty:
        story.append(Paragraph("No entries for this selection.", styles["Normal"]))
    else:
        story.append(_table(summ))
        story.append(Spacer(1, 14))
        story.append(Paragraph("Entries", styles["Heading2"]))
        story.append(_table(entries(df, scope)))
    doc.build(story)
    return buf.getvalue()