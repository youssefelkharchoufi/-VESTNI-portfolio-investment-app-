"""Synthèse lisible pour l'interprétation et la présentation (figures + Excel compact).

Usage (racine du dépôt) :  python scripts/make_summary.py [--window 1260] [--out-dir results/synthese]
Entrées : data/processed/returns_daily.csv et universe.csv (créés par scripts/export_returns.py)
Sorties : 4 PNG dans --out-dir (+ ancien Excel compact avec --excel)
Needs: pandas, matplotlib, openpyxl.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.formatting.rule import ColorScaleRule  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.statistics import (compute_statistical_estimates, pair_portfolio_risk,  # noqa: E402
                            sector_correlation, top_correlated_pairs)

PALETTE = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b",
           "#e377c2", "#7f7f7f", "#bcbd22", "#17becf", "#393b79"]


# ------------------------------------------------------------------ figures
def fig_risk_return(e, sectors, colors, title, path, synthetic=()):
    df = pd.DataFrame({"mu": 100 * e.mu_stat, "vol": 100 * e.volatility,
                       "sector": sectors.reindex(e.mu_stat.index)})
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for s, g in df.groupby("sector"):
        ax.scatter(g.vol, g.mu, s=40, color=colors[s], label=s, alpha=.9, edgecolor="white", linewidth=.5)
    syn = [t for t in synthetic if t in df.index]
    if syn:   # synthetic (non-market) assets: black diamonds, labelled
        ax.scatter(df.vol[syn], df.mu[syn], s=70, marker="D", facecolor="none", edgecolor="black", linewidth=1.5,
                   label="actif SYNTHÉTIQUE (non réel)", zorder=5)
        for t in syn:
            ax.annotate(f"{t} (synth.)", (df.vol[t], df.mu[t]), textcoords="offset points", xytext=(6, -10), fontsize=8)
    for t in df.mu.nlargest(6).index.union(df.vol.nsmallest(2).index):
        ax.annotate(t, (df.vol[t], df.mu[t]), textcoords="offset points", xytext=(5, 4), fontsize=8)
    ax.set(xlabel="Volatilité à 20 jours (%)", ylabel="Rendement attendu à 20 jours (%)", title=title)
    ax.grid(alpha=.3)
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.01, .5), title="Secteur")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def fig_sector_corr(mats, titles, path):
    fig, axes = plt.subplots(1, 2, figsize=(17, 8), constrained_layout=True)
    for ax, M, t in zip(axes, mats, titles):
        im = ax.imshow(M.to_numpy(), cmap="RdYlBu_r", vmin=-0.2, vmax=1)
        ax.set_xticks(range(len(M))); ax.set_xticklabels(M.columns, rotation=45, ha="right", fontsize=9)
        ax.set_yticks(range(len(M))); ax.set_yticklabels(M.index, fontsize=9)
        for i in range(len(M)):
            for j in range(len(M)):
                v = M.iat[i, j]
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                        color="white" if v > .75 or v < 0 else "black")
        ax.set_title(t, fontsize=11)
    fig.colorbar(im, ax=axes, shrink=.75, label="corrélation moyenne entre secteurs (diagonale : au sein du secteur)")
    fig.savefig(path, dpi=150); plt.close(fig)


def fig_pairs(corr, title, path, n=8):
    hi, lo = top_correlated_pairs(corr, n, True), top_correlated_pairs(corr, n, False)
    d = pd.concat([hi, lo], ignore_index=True)
    labels = d.asset_1 + " / " + d.asset_2
    colors = ["#d62728"] * len(hi) + ["#1f77b4"] * len(lo)
    fig, ax = plt.subplots(figsize=(9, 7))
    y = np.arange(len(d))[::-1]
    ax.barh(y, d.correlation, color=colors)
    ax.set_yticks(y); ax.set_yticklabels(labels)
    for yi, v in zip(y, d.correlation):
        ax.text(v + (.01 if v >= 0 else -.01), yi, f"{v:.2f}", va="center", ha="left" if v >= 0 else "right", fontsize=9)
    ax.axvline(0, color="black", lw=.8); ax.set_xlim(min(-.05, d.correlation.min() - .1), 1)
    ax.set_xlabel("Corrélation des rendements journaliers"); ax.set_title(title)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def fig_diversification(rows, path):
    labels = [f"{r['pair']}\ncorr. = {r['correlation']:+.2f}" for r in rows]
    x = np.arange(len(rows)); wd = .38
    fig, ax = plt.subplots(figsize=(11, 6))
    b1 = ax.bar(x - wd / 2, [100 * r["vol_weighted_avg"] for r in rows], wd, color="#aaaaaa",
                label="Risque moyen des deux actions (pondéré 50/50)")
    b2 = ax.bar(x + wd / 2, [100 * r["vol_portfolio"] for r in rows], wd, color="#1f77b4",
                label="Risque du portefeuille 50/50")
    for xi, r in zip(x, rows):
        ax.text(xi + wd / 2, 100 * r["vol_portfolio"] + .15, f"−{100 * r['diversification_gain']:.0f} %",
                ha="center", fontsize=10, fontweight="bold")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("Volatilité à 20 jours (%)"); ax.legend(fontsize=9, loc="upper right")
    ax.set_title("Diversification : deux actions peu corrélées réduisent le risque, deux actions très corrélées non")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# -------------------------------------------------------------------- Excel
HDR = PatternFill("solid", fgColor="1F3864")
FH, FN = Font(name="Arial", size=10, bold=True, color="FFFFFF"), Font(name="Arial", size=10)


def header(ws, row, heads, widths=None):
    for j, h in enumerate(heads, 1):
        c = ws.cell(row=row, column=j, value=h); c.font, c.fill = FH, HDR
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if widths:
        for j, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(j)].width = w


def write_pairs(ws, start, title, pairs, sectors):
    ws.cell(row=start, column=1, value=title).font = Font(name="Arial", size=11, bold=True)
    header(ws, start + 1, ["Rang", "Action 1", "Action 2", "Secteur 1", "Secteur 2", "Corrélation"])
    for k, p in enumerate(pairs.itertuples(), 1):
        r = start + 1 + k
        for j, v in enumerate([k, p.asset_1, p.asset_2, sectors[p.asset_1], sectors[p.asset_2], float(p.correlation)], 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN
        ws.cell(row=r, column=6).number_format = "0.00"
    return start + len(pairs) + 3


def write_matrix(ws, start, title, M):
    ws.cell(row=start, column=1, value=title).font = Font(name="Arial", size=11, bold=True)
    header(ws, start + 1, [""] + list(M.columns))
    for i, (name, row) in enumerate(M.iterrows(), start + 2):
        c = ws.cell(row=i, column=1, value=name); c.font, c.fill = FH, HDR
        for j, v in enumerate(row, 2):
            cell = ws.cell(row=i, column=j, value=None if np.isnan(v) else float(v))
            cell.number_format, cell.font = "0.00", FN
    rng = f"B{start+2}:{get_column_letter(len(M)+1)}{start+1+len(M)}"
    ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=-0.2, start_color="5B9BD5",
                                                      mid_type="num", mid_value=0.3, mid_color="FFFFFF",
                                                      end_type="num", end_value=1, end_color="F8696B"))
    return start + len(M) + 4


def build_excel(path, full, recent, sectors, secc, pairs_full_hi, pairs_full_lo, pairs_rec_lo, div_rows, labels):
    wb = Workbook(); ws = wb.active; ws.title = "Lisez-moi"
    lines = [
        ("Module Statistiques – Synthèse (Équipe 3)", "t"),
        ("Prototype académique. Résultats historiques, incertains, sans valeur de conseil financier.", ""),
        ("", ""),
        ("Feuilles", "b"),
        (f"Actifs : rendement attendu et volatilité à 20 jours de chaque action ({labels[0]} et {labels[1]}).", ""),
        ("Paires : les paires d'actions les plus et les moins corrélées.", ""),
        ("Corr_secteurs : corrélation moyenne entre les 11 secteurs (lecture rapide de la diversification).", ""),
        ("Diversification : exemple chiffré avec des portefeuilles de deux actions (50/50).", ""),
        ("", ""),
        ("Comment lire la corrélation", "b"),
        ("Corrélation forte (proche de 1) : les deux actions évoluent ensemble, elles portent presque le même risque.", ""),
        ("Les regrouper dans un portefeuille ne réduit presque pas le risque : on évite de les cumuler (surtout dans le même secteur).", ""),
        ("Corrélation faible ou négative : les actions se compensent, ce qui réduit le risque du portefeuille. C'est la source de la diversification.", ""),
        ("L'optimiseur de Markowitz fait ce choix automatiquement à partir de la covariance (variance du portefeuille = wᵀΣw).", ""),
        ("", ""),
        ("Définitions", "b"),
        ("Rendement attendu 20j = moyenne des rendements journaliers × 20 ; volatilité 20j = écart-type journalier (n−1) × √20.", ""),
        ("Hypothèse : rendements journaliers indépendants et identiquement distribués (voir rapport). Source des données : portfolio_dataset.xlsx (Yahoo Finance, Adj Close).", ""),
        ("Les valeurs viennent du code Python (src/statistics). Les colonnes Ratio et les colonnes calculées de « Diversification » sont des formules Excel.", ""),
    ]
    for i, (t, k) in enumerate(lines, 1):
        ws.cell(row=i, column=1, value=t).font = Font(name="Arial", size=13 if k == "t" else 10, bold=k in ("t", "b"))
    ws.column_dimensions["A"].width = 140

    ws = wb.create_sheet("Actifs")
    header(ws, 1, ["Ticker", "Secteur", f"Rendement 20j\n{labels[0]}", f"Volatilité 20j\n{labels[0]}", "Ratio\nrdt/vol",
                   f"Rendement 20j\n{labels[1]}", f"Volatilité 20j\n{labels[1]}", "Ratio\nrdt/vol"],
           [10, 24, 16, 16, 10, 16, 16, 10])
    ws.row_dimensions[1].height = 34
    order = sorted(full.mu_stat.index, key=lambda t: (sectors[t], t))
    for r, t in enumerate(order, 2):
        vals = [t, sectors[t], float(full.mu_stat[t]), float(full.volatility[t]), f"=IF(D{r}=0,\"\",C{r}/D{r})",
                float(recent.mu_stat[t]), float(recent.volatility[t]), f"=IF(G{r}=0,\"\",F{r}/G{r})"]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN
            c.number_format = "0.00%" if j in (3, 4, 6, 7) else "0.00" if j in (5, 8) else "General"
    ws.freeze_panes = "C2"; ws.auto_filter.ref = f"A1:H{len(order)+1}"

    ws = wb.create_sheet("Paires")
    header(ws, 1, ["Rang", "Action 1", "Action 2", "Secteur 1", "Secteur 2", "Corrélation"], [7, 12, 12, 26, 26, 13])
    ws.delete_rows(1)
    nxt = write_pairs(ws, 1, f"15 paires les plus corrélées ({labels[0]})", pairs_full_hi, sectors)
    nxt = write_pairs(ws, nxt, f"15 paires les moins corrélées ({labels[0]})", pairs_full_lo, sectors)
    write_pairs(ws, nxt, f"15 paires les moins corrélées ({labels[1]})", pairs_rec_lo, sectors)

    ws = wb.create_sheet("Corr_secteurs")
    ws.column_dimensions["A"].width = 24
    for j in range(2, 14): ws.column_dimensions[get_column_letter(j)].width = 14
    nxt = write_matrix(ws, 1, f"Corrélation moyenne entre secteurs ({labels[0]})", secc[0])
    write_matrix(ws, nxt, f"Corrélation moyenne entre secteurs ({labels[1]})", secc[1])

    ws = wb.create_sheet("Diversification")
    header(ws, 1, ["Portefeuille 50/50", "Corrélation", "Risque action A", "Risque action B",
                   "Risque moyen pondéré", "Risque du portefeuille", "Gain de diversification"],
           [34, 13, 15, 15, 17, 17, 17])
    ws.row_dimensions[1].height = 34
    for r, d in enumerate(div_rows, 2):
        vals = [d["pair"], d["correlation"], d["vol_a"], d["vol_b"], f"=0.5*C{r}+0.5*D{r}",
                f"=SQRT(0.25*C{r}^2+0.25*D{r}^2+2*0.25*B{r}*C{r}*D{r})", f"=1-F{r}/E{r}"]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN
            c.number_format = "0.00" if j == 2 else "0.00%" if j >= 3 else "General"
    n = len(div_rows) + 3
    ws.cell(row=n, column=1, value="Volatilités à 20 jours. Gain = baisse du risque du portefeuille par rapport à la moyenne des risques des deux actions. Illustration historique, pas une recommandation.").font = Font(name="Arial", size=9, italic=True)
    wb.save(path)


# --------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=int, default=1260)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "results" / "synthese")
    ap.add_argument("--excel", action="store_true", help="aussi écrire l'ancien Excel compact (les 2 Excel principaux : scripts/build_excel_*.py)")
    a = ap.parse_args()
    out = a.out_dir; out.mkdir(parents=True, exist_ok=True)

    returns = pd.read_csv(ROOT / "data/processed/returns_daily.csv", index_col=0, parse_dates=True)
    uni = pd.read_csv(ROOT / "data/processed/universe.csv").set_index("ticker")
    sectors = uni["sector"]
    synthetic = list(uni.index[uni["data_source"].astype(str).str.upper().str.contains("SYNTH")]) if "data_source" in uni else []
    full = compute_statistical_estimates(returns, 20)
    recent = compute_statistical_estimates(returns, 20, window=a.window)
    lab = [f"{full.start.year}-{full.end.year}", f"{a.window} derniers jours (≈ {a.window // 252} ans)"]
    colors = {s: PALETTE[i % len(PALETTE)] for i, s in enumerate(sorted(sectors.loc[returns.columns].unique()))}

    secc = [sector_correlation(e.correlation, sectors) for e in (full, recent)]
    fig_risk_return(full, sectors, colors, f"Rendement attendu et risque à 20 jours par action ({lab[0]})", out / "1_risque_rendement.png", synthetic)
    fig_sector_corr(secc, [f"Corrélation entre secteurs ({lab[0]})", f"Corrélation entre secteurs ({lab[1]})"], out / "2_correlation_secteurs.png")
    fig_pairs(full.correlation, f"Paires les plus et les moins corrélées ({lab[0]})", out / "3_paires_correlees.png")

    # exemples de diversification : 2 paires les plus et 2 les moins corrélées (échantillon complet),
    # choisies par règle (pas à la main), puis les 2 moins corrélées de la fenêtre récente
    short = [lab[0], f"{a.window // 252} ans"]
    chosen = [(full, p, short[0]) for p in list(top_correlated_pairs(full.correlation, 2, True).itertuples())
              + list(top_correlated_pairs(full.correlation, 2, False).itertuples())]
    chosen += [(recent, p, short[1]) for p in top_correlated_pairs(recent.correlation, 2, False).itertuples()]
    div = []
    for e, p, per in chosen:
        d = pair_portfolio_risk(e.covariance, p.asset_1, p.asset_2)
        d["pair"] = f"{p.asset_1} / {p.asset_2} ({per})"
        div.append(d)
    fig_diversification(div, out / "4_diversification.png")

    if a.excel:
        build_excel(out / "synthese_statistique.xlsx", full, recent, sectors, secc,
                    top_correlated_pairs(full.correlation, 15, True), top_correlated_pairs(full.correlation, 15, False),
                    top_correlated_pairs(recent.correlation, 15, False), div, lab)
    print("Créé dans", out)
    for d in div:
        print(f"  {d['pair']:<28} corr {d['correlation']:+.2f}  risque moyen {d['vol_weighted_avg']:.2%}  "
              f"portefeuille {d['vol_portfolio']:.2%}  gain {d['diversification_gain']:.0%}")


if __name__ == "__main__":
    main()
