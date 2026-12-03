"""Excel 1 – Synthèse globale : tous les tickers (112 actifs + SPY = 113 lignes + en-tête = 114 lignes)
et matrices de covariance et de corrélation sur les 112 actifs.

Usage (racine du dépôt) :  python scripts/build_excel_synthese.py [--n-days 20] [--window 1260]
Entrées : data/processed/{returns_daily,benchmark_spy_daily,universe}.csv (scripts/export_returns.py)
Sortie  : results/excel/1_synthese_globale.xlsx
"""
import argparse

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter

from excel_common import (CENTER, FILL_BENCH, FILL_SYN, FONT, FONT_B, FONT_H, FILL_H, ROOT, SYNTH_NOTE,
                          head, load_inputs)
from src.statistics import DEFAULT_N_DAYS, compute_n_day_indicators


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-days", type=int, default=DEFAULT_N_DAYS)
    ap.add_argument("--window", type=int, default=1260, help="fenêtre récente en jours (colonnes 'récent')")
    ap.add_argument("--out", default=str(ROOT / "results/excel/1_synthese_globale.xlsx"))
    a = ap.parse_args()

    returns, bench, uni = load_inputs()
    full = compute_n_day_indicators(returns, a.n_days)
    rec = compute_n_day_indicators(returns, a.n_days, window=a.window)
    bfull = compute_n_day_indicators(bench, a.n_days)
    brec = compute_n_day_indicators(bench, a.n_days, window=a.window)
    n = a.n_days

    wb = Workbook()
    ws = wb.active
    ws.title = "Lisez-moi"
    lines = [
        ("Module Statistiques – Excel 1 : synthèse globale (Équipe 3)", "t"),
        ("Prototype académique. Résultats historiques, incertains, sans valeur de conseil financier.", ""),
        ("", ""),
        ("Feuilles", "b"),
        (f"Synthese : une ligne par ticker (112 actifs + SPY, soit 113 lignes + en-tête = 114 lignes) : rendement attendu et volatilité à {n} jours, "
         f"sur toute la période ({full.start:%Y-%m-%d} → {full.end:%Y-%m-%d}, {full.n_obs} jours) et sur les {rec.n_obs} derniers jours "
         f"({rec.start:%Y-%m-%d} → {rec.end:%Y-%m-%d}).", ""),
        (f"Covariance : matrice de covariance à {n} jours, 112 × 112 (toute la période).", ""),
        ("Correlation : matrice de corrélation des rendements journaliers, 112 × 112 (toute la période).", ""),
        ("Les matrices portent sur les 112 actifs investissables ; SPY (benchmark) est exclu, comme de l'optimiseur.", ""),
        ("", ""),
        ("Attention", "b"),
        (SYNTH_NOTE, ""),
        ("SPY (gris) est le benchmark : jamais donné à l'optimiseur.", ""),
        ("", ""),
        ("Définitions", "b"),
        (f"Rendement attendu {n}j = {n} × moyenne des rendements journaliers ; volatilité {n}j = écart-type journalier (n−1) × √{n} ; covariance {n}j = {n} × covariance journalière (n−1).", ""),
        ("Hypothèse : rendements journaliers indépendants et identiques (approximation). Ratio rdt/vol = rendement ÷ volatilité (sans taux sans risque : ce n'est pas le ratio de Sharpe).", ""),
        ("Rang vol. = rang de volatilité parmi les 112 actifs (1 = plus volatil). Les colonnes Ratio et Rang sont des formules ; les autres valeurs viennent du code Python (src/statistics).", ""),
        ("Pour un autre horizon n : voir l'Excel 2 (cellule d'entrée n) ou python scripts/build_excel_synthese.py --n-days N.", ""),
    ]
    for i, (t, k) in enumerate(lines, 1):
        ws.cell(row=i, column=1, value=t).font = FONT_B if k in ("t", "b") else FONT
    ws.column_dimensions["A"].width = 150

    # ---- Synthese : assets (universe order) then SPY last -> rank range is contiguous
    ws = wb.create_sheet("Synthese")
    heads = ["Ticker", "Nom", "Secteur", "Rôle", "Source", f"Rendement {n}j\ntoute période", f"Volatilité {n}j\ntoute période",
             "Ratio\nrdt/vol", "Rang vol.\n(112 actifs)", f"Rendement {n}j\n{rec.n_obs} derniers j.",
             f"Volatilité {n}j\n{rec.n_obs} derniers j.", "Ratio\nrdt/vol"]
    head(ws, 1, heads)
    ws.row_dimensions[1].height = 44
    tickers = list(returns.columns) + ["SPY"]
    n_assets = len(returns.columns)
    last_asset_row = 1 + n_assets
    for r, t in enumerate(tickers, 2):
        is_b = t == "SPY"
        src = bfull if is_b else full
        srr = brec if is_b else rec
        u = uni.loc[t]
        vals = [t, u["name"], u["sector"], "Benchmark" if is_b else "Actif", u["type"],
                float(src.expected_return[t]), float(src.volatility[t]), f'=IF(G{r}=0,"",F{r}/G{r})',
                "" if is_b else f"=RANK(G{r},$G$2:$G${last_asset_row},0)",
                float(srr.expected_return[t]), float(srr.volatility[t]), f'=IF(K{r}=0,"",J{r}/K{r})']
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            c.font = FONT
            c.number_format = {6: "0.00%", 7: "0.00%", 8: "0.00", 9: "0", 10: "0.00%", 11: "0.00%", 12: "0.00"}.get(j, "General")
            if u["type"] == "SYNTHÉTIQUE":
                c.fill = FILL_SYN
            elif is_b:
                c.fill = FILL_BENCH
    for col, w in zip("ABCDEFGHIJKL", (9, 34, 24, 11, 14, 14, 14, 9, 11, 16, 16, 9)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:L{len(tickers) + 1}"

    # ---- matrices
    for name, M, fmt in (("Covariance", full.covariance, "0.0000"),
                         ("Correlation", compute_corr(returns), "0.00")):
        w = wb.create_sheet(name)
        head(w, 1, [""] + list(M.columns))
        for i, idx in enumerate(M.index, 2):
            c = w.cell(row=i, column=1, value=idx)
            c.font, c.fill = FONT_H, FILL_H
            for j, v in enumerate(M.loc[idx], 2):
                cell = w.cell(row=i, column=j, value=float(v))
                cell.number_format, cell.font = fmt, FONT
        for j, t in enumerate(M.columns, 2):          # flag synthetic assets in headers
            if uni.loc[t, "type"] == "SYNTHÉTIQUE":
                w.cell(row=1, column=j).fill = FILL_SYN
                w.cell(row=1, column=j).font = FONT_B
                w.cell(row=j, column=1).fill = FILL_SYN
                w.cell(row=j, column=1).font = FONT_B
        w.freeze_panes = "B2"
        w.column_dimensions["A"].width = 8
        for j in range(2, len(M) + 2):
            w.column_dimensions[get_column_letter(j)].width = 8.5 if name == "Correlation" else 9.5
        rng = f"B2:{get_column_letter(len(M) + 1)}{len(M) + 1}"
        if name == "Correlation":
            w.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=-1, start_color="2166AC",
                                                             mid_type="num", mid_value=0, mid_color="FFFFFF",
                                                             end_type="num", end_value=1, end_color="B2182B"))
    out = a.out
    from pathlib import Path
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    wb.calculation.fullCalcOnLoad = True   # Excel computes the formulas when the file is opened
    wb.save(out)
    print("Créé :", out, f"| {len(tickers) + 1} lignes dans Synthese, matrices {len(full.covariance)}×{len(full.covariance)}")


def compute_corr(returns: pd.DataFrame) -> pd.DataFrame:
    from src.statistics import calculate_correlation
    return calculate_correlation(returns)


if __name__ == "__main__":
    main()
