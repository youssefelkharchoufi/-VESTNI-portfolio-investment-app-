"""Show the statistical estimates on the real dataset and save them as CSV.

Usage (repo root):  python scripts/demo_statistics.py [--horizon 20] [--window 1260] [--method sample]
Needs data/processed/returns_daily.csv (created by scripts/export_returns.py).
Outputs in --out-dir (default results/): mu_stat.csv, volatility.csv, covariance.csv, correlation.csv
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.statistics import compute_statistical_estimates  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, default=20)
    ap.add_argument("--window", type=int, default=None, help="last N days (e.g. 1260 = 5 years)")
    ap.add_argument("--method", choices=["sample", "ledoit_wolf"], default="sample")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "results")
    a = ap.parse_args()

    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    returns = pd.read_csv(ROOT / "data/processed/returns_daily.csv", index_col=0, parse_dates=True)
    e = compute_statistical_estimates(returns, a.horizon, a.window, a.method)

    print(f"{returns.shape[1]} assets | {e.n_obs} daily obs | {e.start.date()} -> {e.end.date()} "
          f"| horizon {e.horizon_days} days | method {e.method}\n")
    table = pd.DataFrame({"mu_stat_%": 100 * e.mu_stat, "vol_%": 100 * e.volatility})
    table["mu/vol"] = table["mu_stat_%"] / table["vol_%"]
    pd.options.display.float_format = "{:.2f}".format
    print("Top 10 expected returns:\n", table.nlargest(10, "mu_stat_%"), "\n")
    print("Lowest 10 volatilities:\n", table.nsmallest(10, "vol_%"), "\n")
    c = e.correlation.stack()
    c = c[c.index.get_level_values(0) < c.index.get_level_values(1)]
    print("Most correlated pairs:\n", c.nlargest(5).round(3), "\n")
    print("Least correlated pairs:\n", c.nsmallest(5).round(3), "\n")

    for name, obj in [("mu_stat", e.mu_stat), ("volatility", e.volatility),
                      ("covariance", e.covariance), ("correlation", e.correlation)]:
        obj.to_csv(out / f"{name}.csv")
    print("Saved: mu_stat.csv, volatility.csv, covariance.csv, correlation.csv in", out)


if __name__ == "__main__":
    main()
