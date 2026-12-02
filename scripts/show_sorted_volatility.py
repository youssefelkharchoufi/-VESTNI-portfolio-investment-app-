"""Affiche les actifs triés par volatilité décroissante (n jours, 20 par défaut) et les enregistre en CSV.

Usage (racine du dépôt) :  python scripts/show_sorted_volatility.py [--n-days 20] [--top 15]
Sortie : results/volatilite_triee_n{n}.csv  (colonnes : rang, actif, secteur, source, volatilite_n_jours)
"""
import argparse

import pandas as pd

from excel_common import ROOT, load_inputs
from src.statistics import DEFAULT_N_DAYS, compute_n_day_indicators


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-days", type=int, default=DEFAULT_N_DAYS)
    ap.add_argument("--top", type=int, default=15, help="nombre de lignes affichées dans le terminal")
    a = ap.parse_args()
    returns, _, uni = load_inputs()
    ind = compute_n_day_indicators(returns, a.n_days)
    df = pd.DataFrame({"rang": range(1, len(ind.sorted_assets) + 1), "actif": ind.sorted_assets,
                       "secteur": uni.loc[ind.sorted_assets, "sector"].to_numpy(),
                       "source": uni.loc[ind.sorted_assets, "type"].to_numpy(),
                       "volatilite_n_jours": ind.sorted_volatility.to_numpy()})
    out = ROOT / "results" / f"volatilite_triee_n{a.n_days}.csv"
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False)
    show = df.assign(volatilite_n_jours=(100 * df["volatilite_n_jours"]).round(2).astype(str) + " %")
    print(f"{len(df)} actifs, n = {a.n_days} jours ({ind.start:%Y-%m-%d} -> {ind.end:%Y-%m-%d}), tri décroissant\n")
    print(show.head(a.top).to_string(index=False))
    print(f"\n... {len(df) - a.top} autres lignes dans {out}")


if __name__ == "__main__":
    main()
