# Statistics module – interface (équipe 3)

**Input** `returns: pd.DataFrame` – index = sorted unique dates, columns = tickers (110 assets, SPY excluded),
simple daily returns in decimals (0.01 = 1 %). Produced by `scripts/export_returns.py` from `Returns_Daily`.

**Entry point**
```python
from src.statistics import compute_statistical_estimates
e = compute_statistical_estimates(returns.loc[:t], horizon_days=20, window=None, method="sample")
```
| Field | Type | Meaning |
|---|---|---|
| `e.mu_stat` | `pd.Series` (name `mu_stat`) | 20-day expected returns, Portfolio A |
| `e.covariance` | `pd.DataFrame` | 20-day covariance Σ (both portfolios) |
| `e.volatility` | `pd.Series` | 20-day volatility per asset |
| `e.correlation` | `pd.DataFrame` | correlation of daily returns (heatmap) |
| `e.n_obs, e.start, e.end` | | observations actually used; `end` = decision date t |

Individual functions: `calculate_mean_returns`, `calculate_volatility`, `calculate_covariance`, `calculate_correlation`
(all take `horizon_days`, `window`, `min_obs`; covariance also `method="sample"|"ledoit_wolf"`).

**Aide à l'interprétation** (`src/statistics/diversification.py`)
- `top_correlated_pairs(corr, n, largest)` : paires les plus / moins corrélées.
- `sector_correlation(corr, sectors)` : corrélation moyenne entre secteurs.
- `pair_portfolio_risk(cov, a, b, weight_a)` : risque d'un portefeuille de deux actions et gain de diversification.

**Conventions (to freeze with the optimizer, ML and evaluation teams)**
- Horizon = 20 trading days (= `target_20d` of `Features_ML`). μ_h = h·μ_daily, Σ_h = h·Σ_daily, σ_h = √h·σ_daily
  (i.i.d. daily returns assumption).
- Variance/covariance: unbiased, divide by n−1. Ledoit-Wolf (sklearn) uses 1/n; shrinkage in `cov.attrs["shrinkage"]`.
- Same tickers, same order in every output. No NaN accepted: invalid input raises an explicit error.
- No look-ahead: functions only see the rows they receive. For a decision at date t pass `returns.loc[:t]`
  (optionally `window=` last rows, e.g. 1260 ≈ 5 years).
- `window` larger than the available data raises (no silent truncation). Default `min_obs=30`.

**Run** (data already included in `data/processed/`, see README.md)
```
pip install numpy pandas scikit-learn openpyxl pytest
python scripts/demo_statistics.py
python -m pytest -v
```
Do not name a folder `statistics` on `sys.path` directly (it would shadow the Python standard library):
always import as `src.statistics` from the repo root.

## Update: 112 assets (incl. 2 synthetic) and n-day indicators
- Universe = `role == Asset` of `portfolio_dataset` (Universe sheet): 110 real stocks + **SYN1, SYN2 (SYNTHETIC, not market data)**. SPY = benchmark, never passed to the optimizer. Team decision to confirm: keep or drop SYN1/SYN2 (flag in `data/processed/universe.csv`, column `data_source`).
- `src.statistics.compute_n_day_indicators(returns, n_days=20, window=None)` -> `NDayIndicators`:
  `expected_return` (n * mean), `volatility` (sqrt(n) * std), `covariance` (n * Cov), `sorted_assets` and `sorted_volatility` (decreasing volatility), `n_obs`, `start`, `end`. `n_days` must be an integer in [1, 1260] (explicit `ValueError` otherwise).
- Files in `results/full_sample/` and `results/window_1260/` are at the 20-day horizon (not annualized).
