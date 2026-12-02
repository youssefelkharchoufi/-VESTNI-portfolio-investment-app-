"""Export daily returns from the Excel dataset to CSV (assets only, benchmark apart).

Usage (from the repository root, Windows or Linux):
    python scripts/export_returns.py --xlsx data/raw/portfolio_dataset.xlsx

Outputs in data/processed/:
    returns_daily.csv          index = date, columns = the 110 assets (no SPY)
    benchmark_spy_daily.csv    SPY daily returns (benchmark, never given to the optimizer)
    universe.csv               ticker, name, sector, role, data_source (real / SYNTHETIC)
Needs: pandas, openpyxl.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.statistics._checks import check_returns  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", type=Path, default=ROOT / "data/raw/portfolio_dataset.xlsx")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data/processed")
    ap.add_argument("--outlier-threshold", type=float, default=0.20)
    args = ap.parse_args()

    raw = pd.read_excel(args.xlsx, sheet_name="Returns_Daily")
    universe = pd.read_excel(args.xlsx, sheet_name="Universe")
    returns = raw.set_index("date").sort_index()

    roles = universe.set_index("ticker")["role"]
    if set(returns.columns) != set(roles.index):
        print("ERROR: tickers differ between Returns_Daily and Universe:",
              set(returns.columns) ^ set(roles.index))
        return 1
    assets = [t for t in returns.columns if roles[t] == "Asset"]
    bench = [t for t in returns.columns if roles[t] == "Benchmark"]

    check_returns(returns[assets])          # raises with an explicit message if invalid
    args.out_dir.mkdir(parents=True, exist_ok=True)
    returns[assets].to_csv(args.out_dir / "returns_daily.csv")
    returns[bench].to_csv(args.out_dir / "benchmark_spy_daily.csv")
    cols = ["ticker", "name", "sector", "role"] + (["data_source"] if "data_source" in universe.columns else [])
    universe[cols].to_csv(args.out_dir / "universe.csv", index=False)
    if "data_source" in universe.columns:
        syn = universe.loc[universe["data_source"].astype(str).str.upper().str.contains("SYNTH"), "ticker"].tolist()
        if syn:
            print(f"WARNING: {len(syn)} SYNTHETIC (non-market) assets in the universe: {syn} "
                  "-> always flag them in results.")

    print(f"{len(assets)} assets, {len(returns)} days, "
          f"{returns.index[0].date()} -> {returns.index[-1].date()}; benchmark: {bench}")
    big = returns[assets].stack()
    big = big[big.abs() > args.outlier_threshold].sort_values()
    print(f"|daily return| > {args.outlier_threshold:.0%}: {len(big)} cases "
          f"(to verify against known events, NOT to correct blindly). Extremes:")
    for (d, t), r in list(big.head(5).items()) + list(big.tail(5).items()):
        print(f"  {d.date()}  {t:6s} {r:+.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
