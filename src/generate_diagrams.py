"""Generate clean architecture and methodology diagrams for Project 2."""

from __future__ import annotations

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

from src.config import FIGURES_DIR


def _draw_box(ax, x, y, w, h, title, subtitle="", facecolor="#EBF3FA", edgecolor="#2B5B84"):
    box = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.02",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.5,
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color="#1B2631")
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=8, color="#34495E")
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color="#1B2631")


def _arrow(ax, x1, y1, x2, y2):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="->", color="#2C3E50", lw=1.4),
    )


def generate_architecture_diagram() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    _draw_box(ax, 0.04, 0.78, 0.25, 0.14, "Raw M5 CSVs", "sales_train, calendar, sell_prices", "#F4F6F7", "#566573")
    _draw_box(ax, 0.38, 0.78, 0.24, 0.14, "SQLite Store Warehouse", "Store CA_1 Top-100 Items\nWide -> Long Daily Panel", "#EBF5FB", "#2471A3")
    _draw_box(ax, 0.71, 0.78, 0.25, 0.14, "SQL & Pandas EDA", "Trend, Weekday, SNAP,\nEvent & Price Effects", "#E8F8F5", "#1E8449")

    _draw_box(ax, 0.08, 0.44, 0.36, 0.16, "28-Day Rolling Forecasting", "Seasonal Naive vs ETS vs LightGBM\n3 Rolling Folds (MAE, RMSSE, Bias)", "#FEF9E7", "#B7950B")
    _draw_box(ax, 0.56, 0.44, 0.36, 0.16, "Safety Stock & ROP Engine", "SS = z*sqrt(L)*sigma, ROP = D_L + SS\nForecast Policy vs Moving-Avg", "#FDEDEC", "#B03A2E")

    _draw_box(ax, 0.08, 0.12, 0.36, 0.16, "Inventory Simulation", "84-Day Lost-Sales Sim\nLead-Time Sensitivity (1,3,5,7d)", "#F5EEF8", "#7D3C98")
    _draw_box(ax, 0.56, 0.12, 0.36, 0.16, "Streamlit Replenishment App", "Item Selector, 28d Forecast,\nROP, Risk Alert & Assumptions", "#EAFAF1", "#196F3D")

    _arrow(ax, 0.29, 0.85, 0.38, 0.85)
    _arrow(ax, 0.62, 0.85, 0.71, 0.85)
    _arrow(ax, 0.46, 0.78, 0.26, 0.60)
    _arrow(ax, 0.54, 0.78, 0.74, 0.60)
    _arrow(ax, 0.26, 0.44, 0.26, 0.28)
    _arrow(ax, 0.44, 0.20, 0.56, 0.20)
    _arrow(ax, 0.74, 0.44, 0.74, 0.28)

    ax.set_title("System Architecture: Demand Forecasting and Stock-Out Prevention", fontsize=11.5, fontweight="bold", pad=10)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_architecture.png", dpi=200)
    plt.close(fig)


def generate_methodology_flowchart() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    steps = [
        (0.03, "1. Filter & Reshape", "CA_1 top-100 items;\nwide -> long SQLite"),
        (0.22, "2. SQL/Pandas EDA", "Trend, weekday, SNAP,\nevent & price analysis"),
        (0.41, "3. Rolling 28d Eval", "3 folds: Naive, ETS,\nLightGBM (MAE/RMSSE)"),
        (0.60, "4. ROP & Safety Stock", "Compute SS & ROP\nunder explicit L, z"),
        (0.79, "5. Sim & Streamlit", "Compare vs MA-28;\ninteractive risk alerts"),
    ]
    for i, (x, title, sub) in enumerate(steps):
        _draw_box(ax, x, 0.36, 0.17, 0.30, title, sub, "#EBF5FB" if i % 2 == 0 else "#E8F8F5", "#2B5B84")
        if i < len(steps) - 1:
            _arrow(ax, x + 0.17, 0.51, steps[i + 1][0], 0.51)

    ax.set_title("End-to-End Methodology Pipeline", fontsize=11.5, fontweight="bold", pad=8)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_methodology_flow.png", dpi=200)
    plt.close(fig)


def main() -> None:
    generate_architecture_diagram()
    generate_methodology_flowchart()
    print("Generated Project 2 architecture and methodology diagrams.")


if __name__ == "__main__":
    main()
