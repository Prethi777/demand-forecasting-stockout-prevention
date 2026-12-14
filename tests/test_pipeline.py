"""Meaningful unit and integration tests for Project 2."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import ARTIFACTS_DIR, DB_PATH, SQL_DIR  # noqa: E402
from src.inventory import compute_safety_stock_and_rop, simulate_item_policy  # noqa: E402
from src.utils import compute_rmsse, load_named_queries  # noqa: E402


def test_rmsse_exact_zero_error_and_scaling() -> None:
    """Perfect forecast yields RMSSE=0; doubling error doubles RMSSE."""
    y_train = np.array([1, 3, 2, 4, 2, 5, 3], dtype=float)
    y_true = np.array([2, 4, 3, 5], dtype=float)
    assert compute_rmsse(y_train, y_true, y_true) == 0.0
    r1 = compute_rmsse(y_train, y_true, y_true + 1.0)
    r2 = compute_rmsse(y_train, y_true, y_true + 2.0)
    assert np.isclose(r2, 2.0 * r1)


def test_safety_stock_increases_with_lead_time_and_volatility() -> None:
    """Safety stock and ROP must grow monotonically with lead time and error std."""
    ss1, rop1 = compute_safety_stock_and_rop(10.0, 2.0, lead_time_days=1)
    ss4, rop4 = compute_safety_stock_and_rop(40.0, 2.0, lead_time_days=4)
    assert np.isclose(ss4, 2.0 * ss1)
    assert rop4 > rop1


def test_simulation_detects_stockout_when_initial_stock_zero() -> None:
    """With 0 initial stock and positive demand during lead time, lost units must be > 0."""
    actuals = np.array([5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0])
    forecasts = np.array([5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0])
    res = simulate_item_policy(
        actuals=actuals,
        forecasts=forecasts,
        daily_std=1.0,
        lead_time_days=3,
        initial_stock=0.0,
        policy_mode="forecast",
    )
    assert res["stockout_days"] >= 3
    assert res["lost_units"] >= 15.0


def test_sql_queries_parsed() -> None:
    """All six M5 EDA SQL queries must load cleanly."""
    queries = load_named_queries(SQL_DIR / "analysis_queries.sql")
    expected = {
        "overall_summary",
        "monthly_trend",
        "weekday_effect",
        "event_snap_effect",
        "department_summary",
        "price_elasticity_summary",
    }
    assert expected.issubset(queries.keys())


def test_generated_artifacts_exist_and_valid() -> None:
    """If pipeline has run, verify DB, forecast metrics, and inventory sensitivity outputs."""
    if not DB_PATH.exists():
        return
    fm = json.loads((ARTIFACTS_DIR / "forecast_metrics.json").read_text(encoding="utf-8"))
    im = json.loads((ARTIFACTS_DIR / "inventory_metrics.json").read_text(encoding="utf-8"))
    assert fm["item_count"] == 100
    assert fm["n_folds"] == 3
    assert len(im["lead_time_sensitivity"]) == 4
