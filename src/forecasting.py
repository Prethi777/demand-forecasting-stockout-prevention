"""28-day multi-horizon demand forecasting across 3 rolling time-based folds."""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

from src.config import (
    ARTIFACTS_DIR,
    FIGURES_DIR,
    FORECAST_HORIZON,
    N_ROLLING_FOLDS,
    RANDOM_SEED,
)
from src.utils import compute_rmsse, set_global_seed

warnings.filterwarnings("ignore", category=UserWarning)


def _seasonal_naive_28(y_train: np.ndarray, horizon: int = FORECAST_HORIZON) -> np.ndarray:
    """7-day seasonal naive forecast repeated over the horizon."""
    last_week = y_train[-7:]
    reps = int(np.ceil(horizon / 7))
    return np.tile(last_week, reps)[:horizon].astype(float)


def _statistical_ets_28(y_train: np.ndarray, horizon: int = FORECAST_HORIZON) -> np.ndarray:
    """Holt-Winters additive seasonal ETS (period=7) on recent active window."""
    # Use last 365 days (or active portion) for fast, stable seasonal estimation
    nz = np.flatnonzero(y_train > 0)
    active = y_train[nz[0] :] if len(nz) > 0 else y_train
    window = active[-365:].astype(float)
    if len(window) < 21 or np.std(window) < 1e-6:
        return np.full(horizon, float(np.mean(window[-28:])))
    try:
        model = ExponentialSmoothing(
            window,
            trend="add",
            damped_trend=True,
            seasonal="add",
            seasonal_periods=7,
            initialization_method="estimated",
        )
        fit = model.fit(optimized=True)
        fc = fit.forecast(horizon)
        return np.clip(np.asarray(fc, dtype=float), 0.0, None)
    except Exception:
        try:
            fit = SimpleExpSmoothing(window, initialization_method="estimated").fit(optimized=True)
            return np.clip(np.asarray(fit.forecast(horizon), dtype=float), 0.0, None)
        except Exception:
            return _seasonal_naive_28(y_train, horizon)


def _build_lgbm_training_frame(
    panel_train: pd.DataFrame, item_price_means: Dict[str, float]
) -> pd.DataFrame:
    """
    Build strictly origin-safe features (lags >= 28 days, always known at forecast
    origin without recursive feedback drift) inside the training window.
    """
    df = panel_train.sort_values(["item_id", "d_num"]).copy()
    g = df.groupby("item_id")["sales"]

    df["lag_28"] = g.shift(28)
    df["lag_35"] = g.shift(35)
    df["lag_42"] = g.shift(42)
    df["roll_mean_7_lag28"] = g.transform(lambda s: s.shift(28).rolling(7).mean())
    df["roll_mean_28_lag28"] = g.transform(lambda s: s.shift(28).rolling(28).mean())
    df["roll_std_28_lag28"] = g.transform(lambda s: s.shift(28).rolling(28).std())
    df["ewm_mean_14_lag28"] = g.transform(
        lambda s: s.shift(28).ewm(span=14, adjust=False).mean()
    )

    df["is_weekend"] = df["wday"].isin([1, 2]).astype(int)  # M5: 1=Sat, 2=Sun
    df["has_event"] = (df["event_type_1"] != "NA").astype(int)
    df["price_vs_mean"] = df["sell_price"] / df["item_id"].map(item_price_means).clip(lower=1e-4)

    for c in ["item_id", "dept_id", "cat_id", "event_type_1"]:
        df[c] = df[c].astype("category")

    # Drop burn-in rows & early pre-launch stretches (keep d_num >= 730)
    df = df[(df["d_num"] >= 730) & df["roll_mean_28_lag28"].notna()].copy()
    return df


LGBM_FEATURES = [
    "item_id",
    "dept_id",
    "cat_id",
    "wday",
    "month",
    "year",
    "snap_CA",
    "is_weekend",
    "has_event",
    "event_type_1",
    "sell_price",
    "price_vs_mean",
    "lag_28",
    "lag_35",
    "lag_42",
    "roll_mean_7_lag28",
    "roll_mean_28_lag28",
    "roll_std_28_lag28",
    "ewm_mean_14_lag28",
]


def _fit_and_predict_lgbm_28(
    panel_train: pd.DataFrame,
    panel_test: pd.DataFrame,
    items_order: List[str],
    horizon: int = FORECAST_HORIZON,
) -> Tuple[np.ndarray, lgb.LGBMRegressor, Dict[str, float]]:
    """Train global LightGBM on training fold and forecast 28 days ahead without recursive drift."""
    item_price_means = panel_train.groupby("item_id")["sell_price"].mean().to_dict()
    train_feat = _build_lgbm_training_frame(panel_train, item_price_means)
    X_train = train_feat[LGBM_FEATURES]
    y_train = train_feat["sales"].to_numpy(dtype=float)

    model = lgb.LGBMRegressor(
        objective="tweedie",
        tweedie_variance_power=1.1,
        n_estimators=400,
        learning_rate=0.04,
        num_leaves=31,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_samples=30,
        random_state=RANDOM_SEED,
        n_jobs=-1,
        verbose=-1,
    )
    model.fit(X_train, y_train)

    # Concatenate train + test metadata to compute exact >=28-day-shifted lags cleanly
    full_df = pd.concat([panel_train, panel_test], ignore_index=True).sort_values(
        ["item_id", "d_num"]
    )
    # Mask test sales as NaN (though shift(28) over 28-day test only ever reads training sales!)
    test_min_d = int(panel_test["d_num"].min())
    full_df["sales_hist"] = np.where(full_df["d_num"] < test_min_d, full_df["sales"], np.nan)
    g = full_df.groupby("item_id")["sales_hist"]

    full_df["lag_28"] = g.shift(28)
    full_df["lag_35"] = g.shift(35)
    full_df["lag_42"] = g.shift(42)
    full_df["roll_mean_7_lag28"] = g.transform(lambda s: s.shift(28).rolling(7).mean())
    full_df["roll_mean_28_lag28"] = g.transform(lambda s: s.shift(28).rolling(28).mean())
    full_df["roll_std_28_lag28"] = g.transform(lambda s: s.shift(28).rolling(28).std())
    full_df["ewm_mean_14_lag28"] = g.transform(
        lambda s: s.shift(28).ewm(span=14, adjust=False).mean()
    )

    test_feat = full_df[full_df["d_num"] >= test_min_d].copy()
    test_feat["is_weekend"] = test_feat["wday"].isin([1, 2]).astype(int)
    test_feat["has_event"] = (test_feat["event_type_1"] != "NA").astype(int)
    test_feat["price_vs_mean"] = (
        test_feat["sell_price"]
        / test_feat["item_id"].map(item_price_means).clip(lower=1e-4)
    )

    for c in ["item_id", "dept_id", "cat_id", "event_type_1"]:
        test_feat[c] = pd.Categorical(test_feat[c], categories=train_feat[c].cat.categories)

    test_feat["pred"] = np.clip(model.predict(test_feat[LGBM_FEATURES]), 0.0, None)
    pred_piv = (
        test_feat.pivot(index="item_id", columns="d_num", values="pred")
        .loc[items_order]
        .sort_index(axis=1)
        .to_numpy(dtype=float)
    )
    return pred_piv, model, item_price_means


def evaluate_rolling_folds(
    panel: pd.DataFrame | None = None,
    horizon: int = FORECAST_HORIZON,
    n_folds: int = N_ROLLING_FOLDS,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    """Evaluate Seasonal Naive, Holt-Winters ETS, and LightGBM over rolling 28-day folds."""
    set_global_seed(RANDOM_SEED)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    if panel is None:
        panel = pd.read_csv(ARTIFACTS_DIR / "ca1_top100_panel.csv")

    max_d = int(panel["d_num"].max())
    items_order = sorted(panel["item_id"].unique().tolist())

    fold_cutoffs = [max_d - (n_folds - k) * horizon for k in range(n_folds)]
    model_names = ["Seasonal Naive (7d)", "Holt-Winters ETS", "LightGBM (Tweedie)"]

    all_preds_rows: List[pd.DataFrame] = []
    fold_summaries: List[Dict[str, Any]] = []
    last_lgbm_model = None

    for fold_idx, cutoff in enumerate(fold_cutoffs, start=1):
        test_start = cutoff + 1
        test_end = cutoff + horizon
        tr_df = panel[panel["d_num"] <= cutoff].copy()
        te_df = panel[(panel["d_num"] >= test_start) & (panel["d_num"] <= test_end)].copy()

        # Pivot ground truth
        tr_piv = tr_df.pivot(index="item_id", columns="d_num", values="sales").loc[items_order]
        te_piv = te_df.pivot(index="item_id", columns="d_num", values="sales").loc[items_order]
        y_true_mat = te_piv.to_numpy(dtype=float)

        preds_map: Dict[str, np.ndarray] = {}
        naive_mat = np.zeros_like(y_true_mat)
        ets_mat = np.zeros_like(y_true_mat)

        for i, item_id in enumerate(items_order):
            y_tr_item = tr_piv.loc[item_id].to_numpy(dtype=float)
            naive_mat[i] = _seasonal_naive_28(y_tr_item, horizon)
            ets_mat[i] = _statistical_ets_28(y_tr_item, horizon)

        lgb_mat, last_lgbm_model, _ = _fit_and_predict_lgbm_28(
            tr_df, te_df, items_order, horizon=horizon
        )

        preds_map["Seasonal Naive (7d)"] = naive_mat
        preds_map["Holt-Winters ETS"] = ets_mat
        preds_map["LightGBM (Tweedie)"] = lgb_mat

        # Per-fold metrics
        fold_entry: Dict[str, Any] = {
            "fold": fold_idx,
            "train_end_d": cutoff,
            "test_start_d": test_start,
            "test_end_d": test_end,
            "test_start_date": str(te_df["date"].min()),
            "test_end_date": str(te_df["date"].max()),
            "models": {},
        }

        for mname in model_names:
            pmat = preds_map[mname]
            mae = float(np.mean(np.abs(y_true_mat - pmat)))
            bias = float(np.mean(pmat - y_true_mat))
            bias_pct = float(100.0 * np.sum(pmat - y_true_mat) / max(np.sum(y_true_mat), 1e-6))
            item_rmsses = [
                compute_rmsse(
                    tr_piv.iloc[i].to_numpy(dtype=float),
                    y_true_mat[i],
                    pmat[i],
                )
                for i in range(len(items_order))
            ]
            fold_entry["models"][mname] = {
                "mae": round(mae, 4),
                "rmsse": round(float(np.mean(item_rmsses)), 4),
                "bias": round(bias, 4),
                "bias_pct": round(bias_pct, 2),
            }
        fold_summaries.append(fold_entry)

        # Save out-of-sample daily predictions for inventory simulation
        te_dates = te_df[["d_num", "d", "date"]].drop_duplicates().sort_values("d_num")
        for i, item_id in enumerate(items_order):
            # Prior 28-day moving average & std at start of fold (for baseline inventory comparison)
            y_hist = tr_piv.iloc[i].to_numpy(dtype=float)
            ma28_mean = float(np.mean(y_hist[-28:]))
            ma28_std = float(np.std(y_hist[-28:], ddof=1))
            # Seasonal naive 28-day residual std as empirical forecast error estimate
            in_sample_resid = y_hist[-28:] - y_hist[-35:-7]
            resid_std_naive = float(np.std(in_sample_resid, ddof=1))

            for h, (_, drow) in enumerate(te_dates.iterrows()):
                all_preds_rows.append(
                    {
                        "fold": fold_idx,
                        "item_id": item_id,
                        "d_num": int(drow["d_num"]),
                        "d": drow["d"],
                        "date": drow["date"],
                        "y_true": float(y_true_mat[i, h]),
                        "pred_naive": float(naive_mat[i, h]),
                        "pred_ets": float(ets_mat[i, h]),
                        "pred_lgbm": float(lgb_mat[i, h]),
                        "ma28_mean": ma28_mean,
                        "ma28_std": ma28_std,
                        "hist_resid_std": resid_std_naive,
                    }
                )

    preds_df = pd.DataFrame(all_preds_rows)

    # Aggregate metrics across all 3 rolling folds
    overall_models: Dict[str, Any] = {}
    for mname in model_names:
        overall_models[mname] = {
            "mae": round(float(np.mean([f["models"][mname]["mae"] for f in fold_summaries])), 4),
            "rmsse": round(float(np.mean([f["models"][mname]["rmsse"] for f in fold_summaries])), 4),
            "bias": round(float(np.mean([f["models"][mname]["bias"] for f in fold_summaries])), 4),
            "bias_pct": round(float(np.mean([f["models"][mname]["bias_pct"] for f in fold_summaries])), 2),
        }

    best_model = min(model_names, key=lambda m: overall_models[m]["rmsse"])
    metrics_payload = {
        "horizon_days": horizon,
        "n_folds": n_folds,
        "item_count": len(items_order),
        "best_model_by_rmsse": best_model,
        "overall_models": overall_models,
        "folds": fold_summaries,
    }

    preds_df.to_csv(ARTIFACTS_DIR / "rolling_predictions.csv", index=False)
    (ARTIFACTS_DIR / "forecast_metrics.json").write_text(
        json.dumps(metrics_payload, indent=2), encoding="utf-8"
    )

    if last_lgbm_model is not None:
        imp = pd.DataFrame(
            {
                "feature": LGBM_FEATURES,
                "importance_gain": last_lgbm_model.booster_.feature_importance(importance_type="gain"),
            }
        ).sort_values("importance_gain", ascending=False)
        imp.to_csv(ARTIFACTS_DIR / "lgbm_feature_importance.csv", index=False)
        joblib.dump(last_lgbm_model, ARTIFACTS_DIR / "lgbm_model.joblib")

    _plot_forecast_figures(metrics_payload, preds_df)
    return metrics_payload, preds_df


def _plot_forecast_figures(metrics_payload: Dict[str, Any], preds_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")

    # 1. Model Comparison Bar Chart (MAE, RMSSE, Bias)
    ov = metrics_payload["overall_models"]
    names = list(ov.keys())
    maes = [ov[n]["mae"] for n in names]
    rmsses = [ov[n]["rmsse"] for n in names]
    biases = [ov[n]["bias"] for n in names]

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.3))
    colors = ["#7F8C8D", "#2980B9", "#27AE60"]

    for ax, vals, title, fmt in [
        (axes[0], maes, "Mean Absolute Error (MAE)", "{:.3f}"),
        (axes[1], rmsses, "M5 RMSSE (Lower is Better)", "{:.3f}"),
        (axes[2], biases, "Mean Forecast Bias (Pred - True)", "{:+.3f}"),
    ]:
        bars = ax.bar(names, vals, color=colors)
        ax.set_title(title)
        ax.tick_params(axis="x", rotation=15)
        if title.startswith("Mean Forecast Bias"):
            ax.axhline(0.0, color="#2C3E50", linestyle="--", linewidth=1.0)
        for bar, val in zip(bars, vals):
            y_pos = val + (0.02 if val >= 0 else -0.05)
            ax.text(bar.get_x() + bar.get_width() / 2, y_pos, fmt.format(val), ha="center", fontsize=8.5)

    fig.suptitle("28-Day Rolling Forecast Comparison (Store CA_1 Top-100 Items, 3 Folds)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_forecast_comparison.png", dpi=200)
    plt.close(fig)

    # 2. Sample Item Aggregate Store Daily Forecast vs Actual (Fold 3)
    f3 = preds_df[preds_df["fold"] == preds_df["fold"].max()].copy()
    agg = f3.groupby("date", as_index=False)[["y_true", "pred_naive", "pred_ets", "pred_lgbm"]].sum()

    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    ax.plot(agg["date"], agg["y_true"], color="#1B2631", linewidth=2.2, marker="o", markersize=4, label="Actual Total Units")
    ax.plot(agg["date"], agg["pred_naive"], color="#7F8C8D", linestyle="--", linewidth=1.6, label="Seasonal Naive (7d)")
    ax.plot(agg["date"], agg["pred_ets"], color="#2980B9", linestyle="-.", linewidth=1.8, label="Holt-Winters ETS")
    ax.plot(agg["date"], agg["pred_lgbm"], color="#27AE60", linewidth=2.0, label="LightGBM (Tweedie)")
    tick_idx = list(range(0, len(agg), 4))
    ax.set_xticks([agg["date"].iloc[i] for i in tick_idx])
    ax.tick_params(axis="x", rotation=35)
    ax.set_ylabel("Total Daily Units (Top 100 Items)")
    ax.set_title("Fold 3 Out-of-Sample 28-Day Aggregate Forecast vs. Actuals")
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_fold3_forecast_vs_actual.png", dpi=200)
    plt.close(fig)


def main() -> None:
    metrics, _ = evaluate_rolling_folds()
    print(f"Rolling 28-day evaluation across {metrics['n_folds']} folds ({metrics['item_count']} items):")
    for name, m in metrics["overall_models"].items():
        print(
            f"  {name:<24} -> MAE={m['mae']:.4f} | RMSSE={m['rmsse']:.4f} | "
            f"Bias={m['bias']:+.4f} ({m['bias_pct']:+.2f}%)"
        )


if __name__ == "__main__":
    main()
