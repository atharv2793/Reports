import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages


def build_pdf(daily: dict, limits: dict, title: str) -> bytes:
    """daily = {pollutant: DataFrame with columns day, max_value, contraventions}."""
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        for pollutant, d in daily.items():
            if d.empty:
                continue
            limit = limits.get(pollutant)
            x = d["day"].astype(str)

            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8.5))
            fig.suptitle(f"{title} - {pollutant}", fontsize=14)

            colors = [
                "#d62728" if (limit is not None and v > limit) else "#1f77b4"
                for v in d["max_value"]
            ]
            ax1.bar(x, d["max_value"], color=colors)
            if limit is not None:
                ax1.axhline(limit, color="red", linestyle="--", label=f"Limit {limit} mg/Nm3")
                ax1.legend(loc="upper right")
            ax1.set_ylabel(f"Daily max 15-min {pollutant} (mg/Nm3)")
            ax1.set_title("Highest 15-minute average per day")

            ax2.bar(x, d["contraventions"], color="#d62728")
            ax2.set_ylabel("Intervals over limit")
            ax2.set_xlabel("Day")
            ax2.set_title("Contravention intervals per day")

            for ax in (ax1, ax2):
                ax.tick_params(axis="x", rotation=90, labelsize=8)
                ax.grid(axis="y", alpha=0.3)

            fig.tight_layout(rect=[0, 0, 1, 0.96])
            pdf.savefig(fig)
            plt.close(fig)

    buf.seek(0)
    return buf.getvalue()