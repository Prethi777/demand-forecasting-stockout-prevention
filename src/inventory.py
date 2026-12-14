"""Safety stock, reorder point (ROP), and daily inventory stock-out simulation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.config import (
    ARTIFACTS_DIR,
    DEFAULT_LEAD_TIME_DAYS,
    FIGURES_DIR,
    INITIAL_STOCK_COVER_DAYS,
    REPLENISHMENT_CYCLE_DAYS,
    SENSITIVITY_LEAD_TIMES,
    TARGET_SERVICE_LEVEL,
    Z_SCORE_95,
)


def compute_safety_stock_and_rop(
    forecast_lead_demand: float,
    daily_error_std: float,
    lead_time_days: int,
    z_score: float = Z_SCORE_95,
) -> Tuple[float, float]:
    """
    Compute Safety Stock (SS) and Reorder Point (ROP):
      SS  = z * sqrt(L) * sigma_daily
      ROP = D_L + SS
    """
    ss = float(z_score * np.sqrt(max(lead_time_days, 1)) * max(daily_error_std, 0.0))
    rop = float(max(forecast_lead_demand, 0.0) + ss)
    return ss, rop


def simulate_item_policy(
    actuals: np.ndarray,
    forecasts: np.ndarray,
    daily_std: float,
    lead_time_days: int,
    initial_stock: float,
    policy_mode: str = "forecast",
    ma_mean: float = 0.0,
    z_score: float = Z_SCORE_95,
    cycle_days: int = REPLENISHMENT_CYCLE_DAYS,
) -> Dict[str, float]:
    """
    Simulate daily (ROP, Q) replenishment over an out-of-sample horizon.
    Orders placed on day t arrive at start of day t + lead_time_days.
    Unmet demand is lost (lost-sales model, matching retail store stock-outs).
    """
    n_days = len(actuals)
    on_hand = float(initial_stock)
    pipeline: Dict[int, float] = {}  # arrival_day -> qty

    stockout_days = 0
    lost_units = 0.0
    total_demand = float(np.sum(actuals))
    ending_stocks: List[float] = []
    orders_placed = 0

    for t in range(n_days):
        # 1. Receive deliveries arriving at start of day t
        if t in pipeline:
            on_hand += pipeline.pop(t)

        # 2. Observe demand and fulfill from on-hand stock
        demand = float(actuals[t])
        if on_hand >= demand:
            on_hand -= demand
        else:
            shortfall = demand - on_hand
            lost_units += shortfall
            stockout_days += 1
            on_hand = 0.0

        ending_stocks.append(on_hand)

        # 3. Compute policy ROP & order quantity at end of day t
        if policy_mode == "forecast":
            end_l = min(t + 1 + lead_time_days, n_days)
            fc_window = forecasts[t + 1 : end_l]
            if len(fc_window) < lead_time_days:
                pad_val = float(np.mean(forecasts[max(0, t - 6) : t + 1]))
                fc_lead = float(np.sum(fc_window) + (lead_time_days - len(fc_window)) * pad_val)
            else:
                fc_lead = float(np.sum(fc_window))
            mean_fc_day = fc_lead / max(lead_time_days, 1)
            _, rop = compute_safety_stock_and_rop(
                fc_lead, daily_std, lead_time_days, z_score=z_score
            )
            order_qty = float(max(1.0, np.ceil(cycle_days * mean_fc_day)))
        else:
            # Moving-Average Baseline
            fc_lead = lead_time_days * ma_mean
            _, rop = compute_safety_stock_and_rop(
                fc_lead, daily_std, lead_time_days, z_score=z_score
            )
            order_qty = float(max(1.0, np.ceil(cycle_days * ma_mean)))

        on_order = sum(pipeline.values())
        inv_position = on_hand + on_order
        if inv_position <= rop:
            # Top up above ROP if needed to cover cycle
            qty = max(order_qty, np.ceil(rop + order_qty * 0.5 - inv_position))
            arrival = t + lead_time_days
            if arrival < n_days:
                pipeline[arrival] = pipeline.get(arrival, 0.0) + qty
            orders_placed += 1

    avg_holding = float(np.mean(ending_stocks))
    fill_rate = 1.0 - (lost_units / max(total_demand, 1e-6))
    return {
        "stockout_days": float(stockout_days),
        "lost_units": float(lost_units),
        "total_demand": total_demand,
        "fill_rate_pct": float(100.0 * fill_rate),
        "avg_holding_stock": avg_holding,
        "orders_placed": float(orders_placed),
    }


def run_inventory_simulation(
    preds_df: pd.DataFrame | None = None,
    forecast_col: str = "pred_lgbm",
    default_lead_time: int = DEFAULT_LEAD_TIME_DAYS,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    """Run Forecast-ROP vs. Moving-Average simulation across 100 items and lead times."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    if preds_df is None:
        preds_df = pd.read_csv(ARTIFACTS_DIR / "rolling_predictions.csv")

    preds_df = preds_df.sort_values(["item_id", "d_num"]).reset_index(drop=True)
    items = sorted(preds_df["item_id"].unique().tolist())

    # Compute per-item empirical error std for forecast model across fold 1 -> apply out-of-sample,
    # or use historical naive residual std so there is zero test leakage.
    item_metrics_rows: List[Dict[str, Any]] = []
    sensitivity_rows: List[Dict[str, Any]] = []

    for lead_l in SENSITIVITY_LEAD_TIMES:
        fc_totals = {"stockout_days": 0.0, "lost_units": 0.0, "total_demand": 0.0, "holding_sum": 0.0}
        ma_totals = {"stockout_days": 0.0, "lost_units": 0.0, "total_demand": 0.0, "holding_sum": 0.0}

        for item_id in items:
            sub = preds_df[preds_df["item_id"] == item_id]
            actuals = sub["y_true"].to_numpy(dtype=float)
            forecasts = sub[forecast_col].to_numpy(dtype=float)
            ma_mean = float(sub["ma28_mean"].iloc[0])
            ma_std = float(sub["ma28_std"].iloc[0])
            fc_std = float(sub["hist_resid_std"].iloc[0])
            init_stock = float(INITIAL_STOCK_COVER_DAYS * ma_mean)

            res_fc = simulate_item_policy(
                actuals=actuals,
                forecasts=forecasts,
                daily_std=fc_std,
                lead_time_days=lead_l,
                initial_stock=init_stock,
                policy_mode="forecast",
            )
            res_ma = simulate_item_policy(
                actuals=actuals,
                forecasts=forecasts,
                daily_std=ma_std,
                lead_time_days=lead_l,
                initial_stock=init_stock,
                policy_mode="moving_avg",
                ma_mean=ma_mean,
            )

            fc_totals["stockout_days"] += res_fc["stockout_days"]
            fc_totals["lost_units"] += res_fc["lost_units"]
            fc_totals["total_demand"] += res_fc["total_demand"]
            fc_totals["holding_sum"] += res_fc["avg_holding_stock"]

            ma_totals["stockout_days"] += res_ma["stockout_days"]
            ma_totals["lost_units"] += res_ma["lost_units"]
            ma_totals["total_demand"] += res_ma["total_demand"]
            ma_totals["holding_sum"] += res_ma["avg_holding_stock"]

            if lead_l == default_lead_time:
                ss_fc, rop_fc = compute_safety_stock_and_rop(
                    lead_l * float(np.mean(forecasts[-28:])), fc_std, lead_l
                )
                ss_ma, rop_ma = compute_safety_stock_and_rop(
                    lead_l * ma_mean, ma_std, lead_l
                )
                item_metrics_rows.append(
                    {
                        "item_id": item_id,
                        "mean_forecast_28d": round(float(np.mean(forecasts[-28:])), 2),
                        "safety_stock_fc": round(ss_fc, 2),
                        "rop_fc": round(rop_fc, 2),
                        "stockout_days_fc": int(res_fc["stockout_days"]),
                        "lost_units_fc": round(res_fc["lost_units"], 1),
                        "avg_holding_fc": round(res_fc["avg_holding_stock"], 2),
                        "rop_ma": round(rop_ma, 2),
                        "stockout_days_ma": int(res_ma["stockout_days"]),
                        "lost_units_ma": round(res_ma["lost_units"], 1),
                        "avg_holding_ma": round(res_ma["avg_holding_stock"], 2),
                    }
                )

        sensitivity_rows.append(
            {
                "lead_time_days": lead_l,
                "forecast_stockout_item_days": int(fc_totals["stockout_days"]),
                "ma_stockout_item_days": int(ma_totals["stockout_days"]),
                "forecast_lost_units": round(fc_totals["lost_units"], 1),
                "ma_lost_units": round(ma_totals["lost_units"], 1),
                "forecast_fill_rate_pct": round(
                    100.0 * (1.0 - fc_totals["lost_units"] / max(fc_totals["total_demand"], 1e-6)), 2
                ),
                "ma_fill_rate_pct": round(
                    100.0 * (1.0 - ma_totals["lost_units"] / max(ma_totals["total_demand"], 1e-6)), 2
                ),
                "forecast_avg_holding_total": round(fc_totals["holding_sum"], 1),
                "ma_avg_holding_total": round(ma_totals["holding_sum"], 1),
            }
        )

    item_df = pd.DataFrame(item_metrics_rows)
    sens_df = pd.DataFrame(sensitivity_rows)
    default_row = sens_df[sens_df["lead_time_days"] == default_lead_time].iloc[0].to_dict()

    summary = {
        "assumptions": {
            "simulation_window_days": int(preds_df["d_num"].nunique()),
            "item_count": len(items),
            "default_lead_time_days": default_lead_time,
            "target_service_level": TARGET_SERVICE_LEVEL,
            "z_score": Z_SCORE_95,
            "replenishment_cycle_days": REPLENISHMENT_CYCLE_DAYS,
            "initial_stock_cover_days": INITIAL_STOCK_COVER_DAYS,
            "forecast_source": forecast_col,
            "note": "M5 contains no true inventory, lead-time, or cost data; recorded sales may understate true demand during unlogged stock-outs (censored demand).",
        },
        "default_lead_time_comparison": default_row,
        "lead_time_sensitivity": sensitivity_rows,
    }

    item_df.to_csv(ARTIFACTS_DIR / "inventory_item_summary.csv", index=False)
    sens_df.to_csv(ARTIFACTS_DIR / "inventory_sensitivity.csv", index=False)
    (ARTIFACTS_DIR / "inventory_metrics.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    _plot_inventory_figures(sens_df)
    return summary, item_df


def _plot_inventory_figures(sens_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4))

    x = np.arange(len(sens_df))
    w = 0.36
    labels = [f"L={int(l)}d" for l in sens_df["lead_time_days"]]

    # 1. Stock-out item-days
    axes[0].bar(x - w / 2, sens_df["ma_stockout_item_days"], width=w, color="#E67E22", label="Moving-Average (28d)")
    axes[0].bar(x + w / 2, sens_df["forecast_stockout_item_days"], width=w, color="#27AE60", label="Forecast-Driven ROP")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels)
    axes[0].set_title("Total Stock-Out Item-Days")
    axes[0].set_ylabel("Item-Days with Lost Sales")
    axes[0].legend(fontsize=8)

    # 2. Lost Units
    axes[1].bar(x - w / 2, sens_df["ma_lost_units"], width=w, color="#E67E22", label="Moving-Average (28d)")
    axes[1].bar(x + w / 2, sens_df["forecast_lost_units"], width=w, color="#27AE60", label="Forecast-Driven ROP")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels)
    axes[1].set_title("Total Lost Units (Unmet Demand)")
    axes[1].set_ylabel("Units")

    # 3. Average Holding Stock
    axes[2].bar(x - w / 2, sens_df["ma_avg_holding_total"], width=w, color="#E67E22", label="Moving-Average (28d)")
    axes[2].bar(x + w / 2, sens_df["forecast_avg_holding_total"], width=w, color="#27AE60", label="Forecast-Driven ROP")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(labels)
    axes[2].set_title("Total Average Holding Stock")
    axes[2].set_ylabel("Units Held / Day (100 Items)")

    fig.suptitle(
        "Inventory Simulation & Lead-Time Sensitivity (100 Items × 84 Days, 95% Service Target)",
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_inventory_sensitivity.png", dpi=200)
    plt.close(fig)


def main() -> None:
    summary, _ = run_inventory_simulation()
    d = summary["default_lead_time_comparison"]
    print(
        f"Default L={d['lead_time_days']}d -> "
        f"Forecast ROP: stockouts={d['forecast_stockout_item_days']} item-days, "
        f"lost={d['forecast_lost_units']:.1f} units (fill={d['forecast_fill_rate_pct']:.2f}%), "
        f"avg_hold={d['forecast_avg_holding_total']:.1f} | "
        f"MA-28: stockouts={d['ma_stockout_item_days']} item-days, "
        f"lost={d['ma_lost_units']:.1f} units (fill={d['ma_fill_rate_pct']:.2f}%), "
        f"avg_hold={d['ma_avg_holding_total']:.1f}"
    )


if __name__ == "__main__":
    main()
