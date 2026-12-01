# Group 4 — ML model comparison

This folder contains only Group 4 ML work. Team 5's optimizer, portfolio construction, and strategy backtest are outside this package.

## Data and target

The `Features_ML` sheet contains 593,780 rows for 110 tickers. `target_20d = (P(t+20)-P(t))/P(t)` is a 20-trading-day simple return. Price-level features are converted into ratios for pooled training, `sector` is categorical, and volume is omitted because it is absent from this workbook.

## Model selection

The script compares Random Forest and Ridge Regression. It chooses the lower validation RMSE (MAE breaks a tie), using an earlier chronological validation period. The historical-mean baseline is reported for context. A 20-day gap protects against overlap in forward targets.

The selected model is retrained using labels available before a later, untouched test period. Test results are reported once and are not used for selection. It is then refit on all known labels to create current predictions. Forecast metrics do not prove portfolio improvement.

## Run on Windows

```powershell
cd "C:\Users\Nebras\Desktop\Group4_ML_Adaptation"
.\.venv\Scripts\Activate.ps1
python run_ml.py
```

## Outputs

- `outputs/model_comparison.json` — validation comparison, selected model, and untouched test metrics.
- `outputs/validation_predictions.csv` — validation predictions used for selection.
- `outputs/holdout_predictions.csv` — final test predictions and actual returns.
- `outputs/predicted_returns.csv` — current predictions for Team 5 with horizon and units.
- `models/selected_model.joblib` — final fitted selected model.

Use `expected_return_20d` from `predicted_returns.csv`; covariance supplied to Team 5's optimizer must use the same 20-day horizon.

## Limitations

The workbook documents survivorship bias in its large-cap universe. This package evaluates return forecasts, not portfolio outcomes. Model settings are fixed for an MVP, not extensively tuned.
