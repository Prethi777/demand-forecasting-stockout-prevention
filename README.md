# Demand Forecasting and Stock-Out Prevention

An end-to-end retail demand forecasting, safety-stock sizing, and replenishment simulation project built on the **M5 Forecasting – Accuracy** dataset (Store `CA_1`, Top-100 items by unit sales).

## Business Problem

Retailers and quick-commerce platforms (Walmart, Blinkit, Zepto) lose revenue during stock-outs and tie up working capital in excess inventory. Using **194,100** daily SKU records (`100` items × `1,941` days from `2011-01-29` to `2016-05-22`, totaling `2,415,461` units sold), this project builds:
1. **SQL & Pandas Exploratory Analysis:** Loads the reshaped store panel into SQLite and quantifies monthly trend, weekday seasonality, SNAP/event effects, and price-regime sensitivity.
2. **28-Day Multi-Horizon Forecasting (3 Rolling Folds):** Compares Seasonal Naive (7-day), Holt-Winters Exponential Smoothing (`ETS`), and Tweedie **LightGBM** using `MAE`, official M5 `RMSSE`, and `Bias`.
3. **Safety Stock, Reorder Points & Lost-Sales Simulation:** Converts forecasts into dynamic Safety Stock and Reorder Points (`ROP`), simulating an 84-day lost-sales replenishment policy against a 28-day Moving-Average baseline across lead times `L = 1, 3, 5, 7` days.
4. **Interactive Streamlit App:** Lets planners pick any SKU, inspect 28-day forecasts, calculate Safety Stock / ROP, trigger stock-out risk alerts, and test lead-time sensitivity.

---

## Architecture Diagram

![System Architecture](reports/figures/fig_architecture.png)

---

## Repository Structure

```text
demand-forecasting-stockout-prevention/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── README.md               # Kaggle / mirror download instructions (raw data excluded)
│   └── raw/                    # Place calendar.csv, sell_prices.csv, sales_train_evaluation.csv
├── sql/
│   ├── schema.sql              # SQLite schema & indexes
│   └── analysis_queries.sql    # Trend, weekday, SNAP/event, department & price SQL queries
├── src/
│   ├── config.py               # Paths, seed (42), store CA_1 top-100, explicit inventory assumptions
│   ├── utils.py                # Seed, SQL loader, M5 RMSSE metric
│   ├── data_prep.py            # Filter CA_1 top-100, reshape wide->long, load SQLite & SQL EDA
│   ├── forecasting.py          # 3 rolling 28-day folds: Seasonal Naive vs ETS vs LightGBM
│   ├── inventory.py            # Safety stock, ROP, lost-sales simulation & lead-time sensitivity
│   ├── generate_diagrams.py    # Architecture & methodology diagrams
│   ├── build_report.py         # Generates reports/report.docx & reports/report.pdf
│   └── run_all.py              # Single-command end-to-end pipeline
├── notebooks/
│   └── 01_m5_eda.ipynb         # Clean EDA notebook
├── app/
│   └── streamlit_app.py        # Streamlit forecasting & stock-out alert app
├── tests/
│   └── test_pipeline.py        # Pytest suite (RMSSE, safety stock, simulation, artifacts)
└── reports/
    ├── report.docx
    ├── report.pdf
    └── figures/
```

---

## Setup & Reproduction (Fresh Clone)

### 1. Download Data
Follow [data/README.md](data/README.md) to place `calendar.csv`, `sell_prices.csv`, and `sales_train_evaluation.csv` under `data/raw/`.

### 2. Create Virtual Environment & Install Dependencies
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Run the Full Pipeline
```bash
python -m src.run_all
```

### 4. Run Tests
```bash
pytest -v
```

### 5. Launch the Streamlit Dashboard
```bash
streamlit run app/streamlit_app.py
```

---

## Key Results (Verified from Executed Code)

### 1. Exploratory Findings (`Store CA_1`, Top 100 Items)
* **Weekday Effect:** Weekend demand peaks on **Sunday (`16.12` units/item-day)** and **Saturday (`15.71`)**, compared to mid-week lows on **Wednesday (`10.24`)** and **Thursday (`10.32`)**.
* **SNAP & Events:** **SNAP Days** average `13.29` units/item-day vs. `12.08` on Regular Days (`+10.0%`). National holidays drop to `10.16` (`31.56%` zero-sales days, reflecting store closures / holiday schedules).
* **Price Effect:** Discounted periods (`<= -5%` vs. item mean) average **`17.73` units/item-day** vs. `11.98` at regular prices and `10.96` at premium prices (`>= +5%`).

### 2. 28-Day Rolling Forecast Evaluation (`3` Folds × `100` Items)

| Model | MAE | RMSSE | Mean Bias | Bias (%) |
| :--- | ---: | ---: | ---: | ---: |
| Seasonal Naive (7d) | 6.0843 | 0.8190 | -0.1398 | -1.16% |
| Holt-Winters ETS | 5.1201 | 0.6665 | +0.2099 | +2.03% |
| **LightGBM (Tweedie)** | **5.0483** | **0.6616** | **-0.1238** | **-1.08%** |

### 3. Inventory Simulation & Lead-Time Sensitivity (`100` Items × `84` Days)

| Lead Time | Policy | Stock-Out Item-Days | Lost Units | Fill Rate (%) | Avg Holding Stock |
| :---: | :--- | ---: | ---: | ---: | ---: |
| 1 day | Moving-Average (28d) | 395 | 4,070.4 | 95.65% | 5,221.7 |
| 1 day | **Forecast-Driven ROP** | **90** | **467.9** | **99.50%** | 6,022.2 |
| **3 days (Default)** | Moving-Average (28d) | 512 | 5,160.1 | 94.48% | 6,016.2 |
| **3 days (Default)** | **Forecast-Driven ROP** | **187** | **1,629.0** | **98.26%** | 6,777.0 |
| 5 days | Moving-Average (28d) | 569 | 5,934.2 | 93.65% | 6,559.7 |
| 5 days | **Forecast-Driven ROP** | **229** | **2,190.6** | **97.66%** | 7,285.3 |
| 7 days | Moving-Average (28d) | 569 | 5,898.6 | 93.69% | 7,177.8 |
| 7 days | **Forecast-Driven ROP** | **243** | **2,356.5** | **97.48%** | 7,825.5 |

At the default 3-day lead time, Forecast-Driven ROP cuts stock-out item-days by **63.5%** (`512 → 187`) and lost units by **68.4%** (`5,160.1 → 1,629.0`), raising fill rate from `94.48%` to **`98.26%`** (above the `95%` target).

---

## Visual Outputs

| Weekday & Event Effects | Forecast Comparison | Lead-Time Sensitivity |
| :---: | :---: | :---: |
| ![EDA](reports/figures/fig_weekday_event_effects.png) | ![Forecasts](reports/figures/fig_forecast_comparison.png) | ![Inventory](reports/figures/fig_inventory_sensitivity.png) |

---

## Honest Limitations & Explicit Assumptions

1. **No True Inventory, Lead-Time, or Cost Data in M5:** All replenishment parameters are explicitly assumed: default supplier lead time `L = 3` days (swept over `1, 3, 5, 7`), target service level `95%` (`z = 1.6449`), replenishment cycle `7` days, initial stock = `10` days of cover, and lost-sales (non-backlogged) demand.
2. **Censored Demand:** M5 records *observed unit sales*, not unconstrained demand. Across the top 100 items, `19.46%` of item-days record zero sales (`0` units). Whenever an item stocked out on the shelf, recorded sales (`0` or capped units) understate true customer demand.
3. **Single-Store Scope:** Results cover `CA_1` top 100 items (~`12.44` units/item-day) to remain lightweight on a laptop; slower intermittent SKUs (`< 1` unit/day) require Croston/SBA or zero-inflated policies.
