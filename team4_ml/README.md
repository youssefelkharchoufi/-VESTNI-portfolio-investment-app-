# Group 4 — Client-selected horizon ML

This package predicts returns over a horizon supplied by the client at run time. It does not assume a fixed 20-day target.

## Horizon definition

The client supplies a positive whole number and unit: days, weeks, months, or years. The target for each ticker is:

`P(first trading date on or after date + selected calendar horizon) / P(date) - 1`

So a one-month horizon means one calendar month, not a hard-coded count of trading rows. Weekends and market holidays are handled by selecting the next available trading date. The pipeline rebuilds the target from `Prices_Daily` and does not use the workbook's fixed `target_20d` label. Historical features come from `Features_ML`.

The horizon also affects validation and test eligibility: a training label is only used in a partition if its target end date is before the next partition begins. If a selected horizon leaves too little history to train and evaluate, the pipeline raises a clear error.

## Site integration contract

The site should call the Python function when the client submits the form. The site passes its selected calendar value and unit, then displays the report and predictions returned by the function:

```python
from team4_ml.src.ml_pipeline import run_ml_pipeline

result = run_ml_pipeline(
    workbook_path="data/portfolio_dataset.xlsx",
    horizon_value=6,
    horizon_unit="months",
)
metrics = result["report"]
predictions = result["predictions"]
tickers_vector = result["tickers_vector"]
expected_returns_vector = result["expected_returns_vector"]
ranking = result["ranking"]
```

In the actual app, replace `6` and `"months"` with the values selected by the client. Call on a submit button, not on every form rerun, because fitting and evaluation take time. Group 4 returns two paired 112-component vectors: `tickers_vector` and `expected_returns_vector`, sorted together by return from high to low. The `ranking` table and CSV have the same order. Team 5 must reorder the expected-return values to match its covariance ticker order before optimization, and calculate covariance over the same selected horizon.

## Run manually

```powershell
python run_ml.py --horizon-value 1 --horizon-unit months
python run_ml.py --horizon-value 6 --horizon-unit months
python run_ml.py --horizon-value 1 --horizon-unit years
```

The accepted units are `days`, `weeks`, `months`, and `years`. Keep the workbook at `data/portfolio_dataset.xlsx` or pass another path when calling `run_ml_pipeline`.

## Outputs

For each horizon, the runner writes versioned metrics, validation/test predictions, and a fitted model under `outputs/` and `models/`. It also updates `outputs/predicted_returns.csv` as the latest Team 5 handoff. The prediction file contains ticker, prediction date, calendar target date, `expected_return`, horizon value/unit, and return units. `expected_returns_ranking_<horizon>.csv` contains exactly the ticker and expected-return columns, sorted descending. `expected_return_vectors_<horizon>.json` stores the two aligned vectors plus horizon metadata.

The model comparison is run separately for each requested horizon: the horizon changes the target, validation split embargo, selected model, metrics, and predictions. Forecast accuracy does not by itself prove portfolio improvement.

## Model and data limitations

The workbook documents survivorship bias in its current universe. Random Forest and Ridge are compared using chronological validation; the final chronological test is not used for model selection. Model hyperparameters remain a simple MVP configuration.


