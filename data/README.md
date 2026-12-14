# M5 Forecasting - Accuracy Dataset

This project uses the **M5 Forecasting - Accuracy** dataset (Walmart retail sales across 1,941+ days, filtered to store `CA_1` and its top 100 items by unit volume for fast local execution). Raw CSV files are **not** committed to Git (`.gitignore` excludes `data/raw/` and `data/*.db`).

## Download Instructions

### Option A: Kaggle Competition Page
1. Visit: https://www.kaggle.com/competitions/m5-forecasting-accuracy/data
2. Sign in, open the **Rules** tab and click **I Understand and Accept**, then click **Download All**.
3. Extract `calendar.csv`, `sell_prices.csv`, and `sales_train_evaluation.csv` into `data/raw/`.

### Option B: Public Research Mirror (Nixtla M5 Archive)
If Kaggle competition download is restricted on your account, you can fetch the M5 archive used by `datasetsforecast`:
```powershell
Invoke-WebRequest -Uri "https://github.com/Nixtla/m5-forecasts/raw/main/datasets/m5.zip" -OutFile "data\raw\m5.zip"
Expand-Archive -Path "data\raw\m5.zip" -DestinationPath "data\raw" -Force
```
Ensure `calendar.csv`, `sell_prices.csv`, and `sales_train_evaluation.csv` (or `sales_train_validation.csv`) are present directly inside `data/raw/` (or `data/raw/datasets/`).
