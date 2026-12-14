"""Load M5 CSVs, filter to store CA_1 top-100 items, reshape to long format, and run SQL EDA."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.config import (
    ARTIFACTS_DIR,
    DB_PATH,
    FIGURES_DIR,
    RAW_DATA_DIR,
    SQL_DIR,
    TARGET_STORE_ID,
    TOP_N_ITEMS,
)
from src.utils import load_named_queries


def find_raw_file(filename: str, raw_dir: Path = RAW_DATA_DIR) -> Path:
    """Locate an M5 CSV directly under data/raw/ or one nested subfolder."""
    direct = raw_dir / filename
    if direct.exists():
        return direct
    matches = list(raw_dir.rglob(filename))
    if matches:
        return matches[0]
    raise FileNotFoundError(
        f"Missing {filename} in {raw_dir}. See data/README.md for download instructions."
    )


def build_sqlite_and_panel(
    raw_dir: Path = RAW_DATA_DIR,
    db_path: Path = DB_PATH,
    store_id: str = TARGET_STORE_ID,
    top_n: int = TOP_N_ITEMS,
) -> pd.DataFrame:
    """
    Filter M5 sales to one store and its top-N items, reshape wide d_1..d_T to long
    daily rows, merge calendar & sell prices, and persist into SQLite + Parquet/CSV.
    """
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    cal_path = find_raw_file("calendar.csv", raw_dir)
    price_path = find_raw_file("sell_prices.csv", raw_dir)
    try:
        sales_path = find_raw_file("sales_train_evaluation.csv", raw_dir)
    except FileNotFoundError:
        sales_path = find_raw_file("sales_train_validation.csv", raw_dir)

    calendar = pd.read_csv(cal_path)
    if "d" not in calendar.columns:
        calendar["d"] = [f"d_{i}" for i in range(1, len(calendar) + 1)]
    for col in ["event_name_1", "event_type_1", "event_name_2", "event_type_2"]:
        if col in calendar.columns:
            calendar[col] = calendar[col].fillna("NA")

    # Read sales and filter immediately to target store
    sales_raw = pd.read_csv(sales_path)
    store_sales = sales_raw[sales_raw["store_id"] == store_id].copy()
    if store_sales.empty:
        raise ValueError(f"No rows found for store_id={store_id} in {sales_path}")

    d_cols = [c for c in store_sales.columns if c.startswith("d_")]
    store_sales["total_units_sold"] = store_sales[d_cols].sum(axis=1)
    top_sales = (
        store_sales.sort_values("total_units_sold", ascending=False)
        .head(top_n)
        .copy()
        .reset_index(drop=True)
    )

    top_sales["zero_sales_days"] = (top_sales[d_cols] == 0).sum(axis=1)
    top_sales["pct_zero_days"] = np.round(
        100.0 * top_sales["zero_sales_days"] / len(d_cols), 2
    )

    items_meta = top_sales[
        [
            "item_id",
            "dept_id",
            "cat_id",
            "store_id",
            "state_id",
            "total_units_sold",
            "zero_sales_days",
            "pct_zero_days",
        ]
    ].copy()

    # Reshape wide -> long
    long_df = top_sales[["item_id"] + d_cols].melt(
        id_vars=["item_id"], var_name="d", value_name="sales"
    )
    long_df["d_num"] = long_df["d"].str.slice(2).astype(int)

    cal_sub = calendar[["d", "date", "wm_yr_wk"]].copy()
    long_df = long_df.merge(cal_sub, on="d", how="left")

    prices = pd.read_csv(price_path)
    prices_sub = prices[
        (prices["store_id"] == store_id)
        & (prices["item_id"].isin(items_meta["item_id"]))
    ][["item_id", "wm_yr_wk", "sell_price"]].copy()

    long_df = long_df.merge(prices_sub, on=["item_id", "wm_yr_wk"], how="left")
    # Forward/backfill missing early sell_price within item only if price exists later
    long_df = long_df.sort_values(["item_id", "d_num"]).reset_index(drop=True)
    long_df["sell_price"] = long_df.groupby("item_id")["sell_price"].ffill().bfill()

    # Persist to SQLite
    if db_path.exists():
        db_path.unlink()
    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")

    cal_db = calendar.rename(
        columns={"snap_CA": "snap_ca", "snap_TX": "snap_tx", "snap_WI": "snap_wi"}
    )[
        [
            "d",
            "date",
            "wm_yr_wk",
            "weekday",
            "wday",
            "month",
            "year",
            "event_name_1",
            "event_type_1",
            "event_name_2",
            "event_type_2",
            "snap_ca",
            "snap_tx",
            "snap_wi",
        ]
    ]

    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)
        cal_db.to_sql("calendar", conn, if_exists="append", index=False)
        items_meta.to_sql("items", conn, if_exists="append", index=False)
        long_df[["item_id", "d", "date", "sales", "sell_price"]].to_sql(
            "daily_sales", conn, if_exists="append", index=False
        )
        conn.commit()

    # Merge full calendar & item metadata for fast modeling panel
    panel = (
        long_df.merge(
            calendar[
                [
                    "d",
                    "weekday",
                    "wday",
                    "month",
                    "year",
                    "event_name_1",
                    "event_type_1",
                    "snap_CA",
                ]
            ],
            on="d",
            how="left",
        )
        .merge(items_meta[["item_id", "dept_id", "cat_id"]], on="item_id", how="left")
        .sort_values(["item_id", "d_num"])
        .reset_index(drop=True)
    )
    panel.to_csv(ARTIFACTS_DIR / "ca1_top100_panel.csv", index=False)
    items_meta.to_csv(ARTIFACTS_DIR / "ca1_top100_items.csv", index=False)
    return panel


def run_sql_eda(db_path: Path = DB_PATH) -> Dict[str, pd.DataFrame]:
    """Run SQL exploratory queries and save summary tables + EDA figures."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    queries = load_named_queries(SQL_DIR / "analysis_queries.sql")
    results: Dict[str, pd.DataFrame] = {}

    with sqlite3.connect(db_path) as conn:
        for name, sql in queries.items():
            df = pd.read_sql_query(sql, conn)
            results[name] = df
            df.to_csv(ARTIFACTS_DIR / f"sql_{name}.csv", index=False)

    payload = {
        "overall_summary": results["overall_summary"].to_dict(orient="records")[0],
        "weekday_effect": results["weekday_effect"].to_dict(orient="records"),
        "event_snap_effect": results["event_snap_effect"].to_dict(orient="records"),
        "department_summary": results["department_summary"].to_dict(orient="records"),
        "price_elasticity_summary": results["price_elasticity_summary"].to_dict(orient="records"),
    }
    (ARTIFACTS_DIR / "sql_metrics.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    _plot_eda_figures(results)
    return results


def _plot_eda_figures(results: Dict[str, pd.DataFrame]) -> None:
    sns.set_theme(style="whitegrid", context="notebook")

    # 1. Monthly Trend
    m_df = results["monthly_trend"].copy()
    fig, ax = plt.subplots(figsize=(10.5, 4.5))
    ax.plot(m_df["year_month"], m_df["mean_daily_units_per_item"], color="#1F618D", linewidth=2.0)
    tick_idx = list(range(0, len(m_df), 4))
    ax.set_xticks([m_df["year_month"].iloc[i] for i in tick_idx])
    ax.tick_params(axis="x", rotation=45)
    ax.set_xlabel("Month")
    ax.set_ylabel("Mean Daily Units Sold / Item")
    ax.set_title("Store CA_1 Top-100 Items: Monthly Demand Trend (2011–2016)")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_monthly_trend.png", dpi=200)
    plt.close(fig)

    # 2. Weekday & Event/SNAP Effects
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    w_df = results["weekday_effect"].sort_values("wday")
    axes[0].bar(w_df["weekday"].str.slice(0, 3), w_df["mean_daily_units_per_item"], color="#2E86AB")
    axes[0].set_title("Weekday Seasonality Effect")
    axes[0].set_ylabel("Mean Units / Item-Day")
    for idx, val in enumerate(w_df["mean_daily_units_per_item"]):
        axes[0].text(idx, val + 0.15, f"{val:.2f}", ha="center", fontsize=8.5)

    e_df = results["event_snap_effect"].copy()
    axes[1].barh(e_df["day_category"], e_df["mean_daily_units_per_item"], color="#28B463")
    axes[1].set_title("SNAP & Calendar Event Effect")
    axes[1].set_xlabel("Mean Units / Item-Day")
    for idx, val in enumerate(e_df["mean_daily_units_per_item"]):
        axes[1].text(val + 0.1, idx, f"{val:.2f}", va="center", fontsize=8.5)
    axes[1].set_xlim(0, e_df["mean_daily_units_per_item"].max() * 1.18)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_weekday_event_effects.png", dpi=200)
    plt.close(fig)

    # 3. Price Regime Effect
    p_df = results["price_elasticity_summary"].copy()
    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    bars = ax.bar(p_df["price_regime"], p_df["mean_daily_units_per_item"], color=["#27AE60", "#2980B9", "#E67E22"][: len(p_df)])
    ax.set_ylabel("Mean Units / Item-Day")
    ax.set_title("Within-Item Price Regime vs. Average Daily Sales")
    for bar, (_, row) in zip(bars, p_df.iterrows()):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.15,
            f"{row['mean_daily_units_per_item']:.2f}\n(zero={row['zero_sales_pct']:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax.set_ylim(0, p_df["mean_daily_units_per_item"].max() * 1.25)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_price_effect.png", dpi=200)
    plt.close(fig)


def main() -> None:
    print(f"Reshaping M5 data for store {TARGET_STORE_ID} top {TOP_N_ITEMS} items...")
    panel = build_sqlite_and_panel()
    print(f"Loaded panel: {len(panel):,} daily item rows across {panel['item_id'].nunique()} items.")
    results = run_sql_eda()
    ov = results["overall_summary"].iloc[0]
    print(
        f"SQL EDA summary: {int(ov['item_count'])} items × {int(ov['day_count'])} days "
        f"({ov['min_date']} to {ov['max_date']}), total={int(ov['total_units_sold']):,} units, "
        f"zero-day={ov['zero_sales_day_pct']:.2f}%"
    )


if __name__ == "__main__":
    main()
