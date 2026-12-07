import io
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

LINES_PER_PAGE = 55


def _wrapped(body: str) -> list:
    out = []
    for line in body.split("\n"):
        out.extend(textwrap.wrap(line, 105) or [""])
    return out


def _text_pages(pdf, title: str, body: str):
    lines = _wrapped(body)
    for start in range(0, max(len(lines), 1), LINES_PER_PAGE):
        fig = plt.figure(figsize=(8.27, 11.69))
        head = title if start == 0 else f"{title} (continued)"
        fig.text(0.07, 0.95, head, fontsize=13, weight="bold", va="top")
        y = 0.90
        for line in lines[start:start + LINES_PER_PAGE]:
            fig.text(0.07, y, line, fontsize=9, va="top", family="monospace")
            y -= 0.017
        pdf.savefig(fig)
        plt.close(fig)


def build_report_pdf(charts: list, text: str, title: str) -> bytes:
    """charts: matplotlib figures, added after the text pages. text: the report text."""
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        _text_pages(pdf, title, text)
        for fig in charts:
            pdf.savefig(fig)
    buf.seek(0)
    return buf.getvalue()