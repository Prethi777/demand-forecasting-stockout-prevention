"""Streamlit dashboard for 28-Day M5 Demand Forecasting, Reorder Point & Stock-Out Alerting."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (  # noqa: E402
    ARTIFACTS_DIR,
    DEFAULT_LEAD_TIME_DAYS,
    FIGURES_DIR,
    INITIAL_STOCK_COVER_DAYS,
    REPLENISHMENT_CYCLE_DAYS,
    TARGET_STORE_ID,
)
from src.inventory import compute_safety_stock_and_rop, simulate_item_policy  # noqa: E402

st.set_page_config(
    page_title="Demand Forecasting & Stock-Out Prevention",
    layout="wide",
)

SERVICE_Z_MAP = {
    "90% (z = 1.28)": 1.2816,
    "95% (z = 1.64)": 1.6449,
    "99% (z = 2.33)": 2.3263,
}


@st.cache_data
def load_csv_artifact(filename: str) -> pd.DataFrame | None:
    p = ARTIFACTS_DIR / filename
    return pd.read_csv(p) if p.exists() else None


@st.cache_data
def load_json_artifact(filename: str):
    p = ARTIFACTS_DIR / filename
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> None:
    st.title("Retail Demand Forecasting & Stock-Out Prevention")
    st.caption(
        f"M5 Forecasting Accuracy — Store `{TARGET_STORE_ID}` Top-100 Items | "
        "28-Day Rolling Forecasts, Safety Stock, Reorder Points & Stock-Out Risk Alerts."
    )

    preds_df = load_csv_artifact("rolling_predictions.csv")
    items_df = load_csv_artifact("ca1_top100_items.csv")
    forecast_metrics = load_json_artifact("forecast_metrics.json")
    inventory_metrics = load_json_artifact("inventory_metrics.json")
    sens_df = load_csv_artifact("inventory_sensitivity.csv")

    if preds_df is None or items_df is None or forecast_metrics is None:
        st.error("Artifacts not found. Run `python -m src.run_all` from the project root first.")
        return

    tab_item, tab_policy, tab_eda = st.tabs(
        ["Item Forecast & Stock-Out Alert", "Policy Simulation & Lead-Time Sensitivity", "SQL EDA & Model Comparison"]
    )

    # ------------------------------------------------------------------
    # Tab 1: Item Selector, 28-Day Forecast, ROP & Risk Alert
    # ------------------------------------------------------------------
    with tab_item:
        st.warning(
            "**Honest Scope & Explicit Assumptions:** The M5 dataset contains historical unit sales and prices only—"
            "**no inventory on-hand, supplier lead times, or holding/stock-out costs**. Furthermore, recorded sales can "
            "**understate true demand during unlogged stock-outs (censored demand)**. "
            f"Simulations assume initial stock = {INITIAL_STOCK_COVER_DAYS} days of cover, "
            f"replenishment cycle = {REPLENISHMENT_CYCLE_DAYS} days, and lost-sales dynamics."
        )

        c1, c2, c3, c4 = st.columns([1.4, 1.0, 1.0, 1.0])
        item_list = sorted(items_df["item_id"].tolist())
        selected_item = c1.selectbox("Select SKU (Store CA_1 Top-100)", item_list, index=0)
        lead_time = c2.slider("Assumed Supplier Lead Time (days)", 1, 10, DEFAULT_LEAD_TIME_DAYS, 1)
        service_label = c3.selectbox("Target Service Level", list(SERVICE_Z_MAP.keys()), index=1)
        z_val = SERVICE_Z_MAP[service_label]

        item_preds = preds_df[preds_df["item_id"] == selected_item].sort_values("d_num")
        fold3 = item_preds[item_preds["fold"] == item_preds["fold"].max()].copy()
        daily_fc_mean = float(fold3["pred_lgbm"].mean())
        daily_err_std = float(item_preds["hist_resid_std"].iloc[0])
        ma28_mean = float(item_preds["ma28_mean"].iloc[0])

        lead_demand_fc = float(fold3["pred_lgbm"].iloc[:lead_time].sum()) if lead_time <= len(fold3) else lead_time * daily_fc_mean
        ss, rop = compute_safety_stock_and_rop(lead_demand_fc, daily_err_std, lead_time, z_score=z_val)

        default_on_hand = max(0, int(round(rop * 0.9)))
        current_on_hand = c4.number_input(
            "Current On-Hand Stock (units)", min_value=0, max_value=2000, value=default_on_hand, step=5
        )

        # Risk classification
        if current_on_hand <= rop:
            risk_status = "HIGH STOCK-OUT RISK — REORDER NOW"
            st.error(
                f"**{risk_status}:** On-hand stock ({current_on_hand} units) is at or below Reorder Point "
                f"({rop:.1f} units). Recommended order quantity (7-day cover): **{int(np.ceil(7 * daily_fc_mean))} units**."
            )
        elif current_on_hand <= rop * 1.25:
            risk_status = "MODERATE WATCHLIST"
            st.warning(
                f"**{risk_status}:** On-hand stock ({current_on_hand} units) is within 25% of Reorder Point ({rop:.1f} units)."
            )
        else:
            risk_status = "HEALTHY STOCK"
            st.success(
                f"**{risk_status}:** On-hand stock ({current_on_hand} units) safely exceeds Reorder Point ({rop:.1f} units)."
            )

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("28-Day Forecast Mean (LightGBM)", f"{daily_fc_mean:.2f} / day")
        k2.metric(f"Lead-Time Demand (L={lead_time}d)", f"{lead_demand_fc:.1f} units")
        k3.metric("Safety Stock", f"{ss:.1f} units")
        k4.metric("Reorder Point (ROP)", f"{rop:.1f} units")

        # Plot Fold 3 item 28-day forecast vs actual
        fig, ax = plt.subplots(figsize=(10.5, 4.2))
        ax.plot(fold3["date"], fold3["y_true"], marker="o", linewidth=2.0, color="#1B2631", label="Actual Recorded Sales")
        ax.plot(fold3["date"], fold3["pred_lgbm"], linewidth=2.0, color="#27AE60", label="LightGBM (Tweedie)")
        ax.plot(fold3["date"], fold3["pred_ets"], linestyle="-.", linewidth=1.6, color="#2980B9", label="Holt-Winters ETS")
        ax.plot(fold3["date"], fold3["pred_naive"], linestyle="--", linewidth=1.4, color="#7F8C8D", label="Seasonal Naive (7d)")
        ax.axhline(ma28_mean, color="#E67E22", linestyle=":", linewidth=1.4, label=f"28d Moving Avg ({ma28_mean:.1f})")
        tick_idx = list(range(0, len(fold3), 4))
        ax.set_xticks([fold3["date"].iloc[i] for i in tick_idx])
        ax.tick_params(axis="x", rotation=30)
        ax.set_ylabel("Daily Units")
        ax.set_title(f"{selected_item} — Fold 3 Out-of-Sample 28-Day Forecast vs. Recorded Sales")
        ax.legend(loc="best", fontsize=8.5)
        fig.tight_layout()
        st.pyplot(fig)
        plt.close(fig)

        # Live item simulation across selected lead time
        sim_fc = simulate_item_policy(
            item_preds["y_true"].to_numpy(dtype=float),
            item_preds["pred_lgbm"].to_numpy(dtype=float),
            daily_err_std,
            lead_time,
            float(INITIAL_STOCK_COVER_DAYS * ma28_mean),
            policy_mode="forecast",
            z_score=z_val,
        )
        sim_ma = simulate_item_policy(
            item_preds["y_true"].to_numpy(dtype=float),
            item_preds["pred_lgbm"].to_numpy(dtype=float),
            float(item_preds["ma28_std"].iloc[0]),
            lead_time,
            float(INITIAL_STOCK_COVER_DAYS * ma28_mean),
            policy_mode="moving_avg",
            ma_mean=ma28_mean,
            z_score=z_val,
        )
        st.subheader(f"84-Day Simulation for {selected_item} (Lead Time = {lead_time}d)")
        sim_tbl = pd.DataFrame(
            [
                {
                    "Policy": "Forecast-Driven ROP (LightGBM)",
                    "Stock-Out Days": int(sim_fc["stockout_days"]),
                    "Lost Units": round(sim_fc["lost_units"], 1),
                    "Fill Rate (%)": round(sim_fc["fill_rate_pct"], 2),
                    "Avg Holding Stock": round(sim_fc["avg_holding_stock"], 2),
                },
                {
                    "Policy": "Moving-Average Baseline (28d)",
                    "Stock-Out Days": int(sim_ma["stockout_days"]),
                    "Lost Units": round(sim_ma["lost_units"], 1),
                    "Fill Rate (%)": round(sim_ma["fill_rate_pct"], 2),
                    "Avg Holding Stock": round(sim_ma["avg_holding_stock"], 2),
                },
            ]
        )
        st.dataframe(sim_tbl, use_container_width=True)

    # ------------------------------------------------------------------
    # Tab 2: Store-Wide Policy Simulation & Lead-Time Sensitivity
    # ------------------------------------------------------------------
    with tab_policy:
        st.subheader("Portfolio Simulation Across All 100 Items (84 Out-of-Sample Days)")
        if sens_df is not None:
            st.dataframe(sens_df, use_container_width=True)
        sens_fig = FIGURES_DIR / "fig_inventory_sensitivity.png"
        if sens_fig.exists():
            st.image(str(sens_fig), caption="Inventory Simulation Across Lead Times (1, 3, 5, 7 Days)", use_container_width=True)

    # ------------------------------------------------------------------
    # Tab 3: SQL EDA & Rolling Forecast Comparison
    # ------------------------------------------------------------------
    with tab_eda:
        st.subheader("Rolling 28-Day Forecast Evaluation (3 Folds × 100 Items)")
        ov_rows = [
            {"Model": name, **vals}
            for name, vals in forecast_metrics["overall_models"].items()
        ]
        st.dataframe(pd.DataFrame(ov_rows), use_container_width=True)

        for fname, cap in [
            ("fig_forecast_comparison.png", "MAE, M5 RMSSE, and Forecast Bias Across 3 Rolling Folds"),
            ("fig_fold3_forecast_vs_actual.png", "Aggregate Store Top-100 Daily Forecast vs. Actuals (Fold 3)"),
            ("fig_monthly_trend.png", "Monthly Demand Trend (2011–2016)"),
            ("fig_weekday_event_effects.png", "Weekday & SNAP/Event Demand Effects"),
            ("fig_price_effect.png", "Within-Item Price Regime vs. Average Sales"),
        ]:
            fp = FIGURES_DIR / fname
            if fp.exists():
                st.image(str(fp), caption=cap, use_container_width=True)


if __name__ == "__main__":
    main()
