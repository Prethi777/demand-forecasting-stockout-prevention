"""Project 2 configuration, paths, random seed, and explicit inventory assumptions."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "m5_store.db"
SQL_DIR = PROJECT_ROOT / "sql"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

RANDOM_SEED = 42

# Scope: one Walmart store and its top 100 items by total unit sales
TARGET_STORE_ID = "CA_1"
TOP_N_ITEMS = 100

# Forecasting setup: 28-day horizon evaluated across 3 rolling non-overlapping folds
FORECAST_HORIZON = 28
N_ROLLING_FOLDS = 3

# Explicit Inventory Policy Assumptions (M5 has no true inventory, lead-time, or cost data)
DEFAULT_LEAD_TIME_DAYS = 3
SENSITIVITY_LEAD_TIMES = [1, 3, 5, 7]
TARGET_SERVICE_LEVEL = 0.95
Z_SCORE_95 = 1.6449
REPLENISHMENT_CYCLE_DAYS = 7
INITIAL_STOCK_COVER_DAYS = 10
MOVING_AVG_WINDOW = 28
