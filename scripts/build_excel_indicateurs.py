"""Excel 2 – Indicateurs dédiés, dynamiques en n (jours de bourse).

Cellule d'entrée : Indicateurs!C3 (n, initialisé à 20). Tout se recalcule avec des formules :
  - rendement sur n jours (n × moyenne journalière) et volatilité sur n jours (√n × écart-type journalier),
  - Volatilite_triee : actifs triés par volatilité décroissante + volatilités correspondantes,
  - Covariance_n : matrice de covariance totale (n × covariance journalière), 112 × 112.
n invalide (non entier, < 1, > 1260, texte, vide) : message dans C4 et résultats vides (jamais d'erreur Excel).
Les bases journalières (moyenne, écart-type, covariance) sont des valeurs calculées par src/statistics.

Usage (racine du dépôt) :  python scripts/build_excel_indicateurs.py [--n-days 20] [--window N]
Sortie : results/excel/2_indicateurs_n_jours.xlsx
"""
import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from excel_common import (CENTER, FILL_IN, FILL_SYN, FONT, FONT_B, FONT_IN, ROOT, SYNTH_NOTE, head, load_inputs)
from src.statistics import DEFAULT_N_DAYS  # noqa: E402
from src.statistics.indicators import MAX_N_DAYS, compute_n_day_indicators


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-days", type=int, default=DEFAULT_N_DAYS, help="valeur initiale de la cellule n")
    ap.add_argument("--window", type=int, default=None, help="derniers jours utilisés pour les bases (défaut : toute la période)")
    ap.add_argument("--out", default=str(ROOT / "results/excel/2_indicateurs_n_jours.xlsx"))
    a = ap.parse_args()

    returns, _, uni = load_inputs()
    base = compute_n_day_indicators(returns, 1, window=a.window)      # n = 1 -> daily mean, std, covariance
    mu_d, sd_d, cov_d = base.expected_return, base.volatility, base.covariance
    tickers = list(returns.columns)
    N = len(tickers)
    assert mu_d.index.tolist() == tickers == cov_d.index.tolist() == cov_d.columns.tolist()
    assert sd_d.nunique() == N, "volatilités ex æquo : le tri par INDEX/MATCH serait ambigu"
    first, last = 8, 7 + N                                            # asset rows in Indicateurs
    period = f"{base.start:%Y-%m-%d} → {base.end:%Y-%m-%d} ({base.n_obs} jours)"

    wb = Workbook()
    ws = wb.active
    ws.title = "Indicateurs"
    ws["A1"] = "Indicateurs sur n jours de bourse – Équipe 3 (statistiques)"
    ws["A1"].font = Font(name="Arial", size=13, bold=True)
    ws["A3"], ws["A4"], ws["A5"] = "n (jours de bourse) → à modifier :", "Statut :", "n valide (VRAI/FAUX) :"
    for r in (3, 4, 5):
        ws.cell(row=r, column=1).font = FONT_B
    ws["C3"] = a.n_days
    ws["C3"].font, ws["C3"].fill = FONT_IN, FILL_IN
    # nested IF: AND() would evaluate INT("abc") and propagate #VALUE! when n is text
    ws["C5"] = "=IF(ISNUMBER(C3),AND(C3>=1,C3<=%d,C3=INT(C3)),FALSE)" % MAX_N_DAYS
    ws["C4"] = '=IF(C5,"OK : n = "&C3&" jours","n invalide : entier entre 1 et %d requis (résultats vides)")' % MAX_N_DAYS
    for c in ("C4", "C5"):
        ws[c].font = FONT_B
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2=str(MAX_N_DAYS), allow_blank=False,
                        showErrorMessage=True, errorTitle="n invalide",
                        error=f"Entrer un entier entre 1 et {MAX_N_DAYS} (jours de bourse).")
    ws.add_data_validation(dv)
    dv.add("C3")
    ws["A6"] = (f"Période des bases journalières : {period}. Rendement(n) = n × moyenne journalière ; volatilité(n) = √n × écart-type journalier (n−1) ; "
                "hypothèse i.i.d. Cellule jaune = entrée utilisateur. Les actifs SYN1/SYN2 (jaune pâle) sont SYNTHÉTIQUES.")
    ws["A6"].font = Font(name="Arial", size=9, italic=True)
    head(ws, 7, ["Ticker", "Secteur", "Source", "Moyenne journalière\n(base)", "Écart-type journalier\n(base)",
                 "Rendement sur n jours", "Volatilité sur n jours"])
    ws.row_dimensions[7].height = 34
    for i, t in enumerate(tickers):
        r = first + i
        u = uni.loc[t]
        vals = [t, u["sector"], u["type"], float(mu_d[t]), float(sd_d[t]),
                f'=IF($C$5,$C$3*D{r},"")', f'=IF($C$5,SQRT($C$3)*E{r},"")']
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            c.font = FONT
            c.number_format = {4: "0.0000%", 5: "0.0000%", 6: "0.00%", 7: "0.00%"}.get(j, "General")
            if u["type"] == "SYNTHÉTIQUE":
                c.fill = FILL_SYN
    for col, w in zip("ABCDEFG", (10, 24, 14, 20, 22, 20, 20)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B8"

    # ---- sorted vectors (LARGE / INDEX-MATCH : fonctionne dans Excel et LibreOffice, sans tableau dynamique)
    wv = wb.create_sheet("Volatilite_triee")
    wv["A1"] = "Actifs triés par volatilité décroissante (sur n jours) et volatilités correspondantes"
    wv["A1"].font = Font(name="Arial", size=12, bold=True)
    wv["A2"] = "=Indicateurs!C4"
    wv["A2"].font = FONT_B
    head(wv, 3, ["Rang", "Actif (vecteur trié)", "Volatilité sur n jours"])
    vol_rng = f"Indicateurs!$G${first}:$G${last}"
    tick_rng = f"Indicateurs!$A${first}:$A${last}"
    for k in range(1, N + 1):
        r = 3 + k
        wv.cell(row=r, column=1, value=k).font = FONT
        wv.cell(row=r, column=3, value=f'=IF(Indicateurs!$C$5,LARGE({vol_rng},A{r}),"")')
        wv.cell(row=r, column=2, value=f'=IF(Indicateurs!$C$5,INDEX({tick_rng},MATCH(C{r},{vol_rng},0)),"")')
        wv.cell(row=r, column=2).font = FONT
        wv.cell(row=r, column=3).font = FONT
        wv.cell(row=r, column=3).number_format = "0.00%"
    for col, w in zip("ABC", (8, 22, 24)):
        wv.column_dimensions[col].width = w
    wv.freeze_panes = "A4"

    # ---- daily covariance base (values) + n-day covariance (formulas)
    wb_ = wb.create_sheet("Base_cov_journaliere")
    wb_["A1"] = f"Base : covariance journalière (n−1), valeurs Python – {period}"
    wb_["A1"].font = FONT_B
    wc = wb.create_sheet("Covariance_n", 2)
    wc["A1"] = '="Matrice de covariance totale sur n jours : n × covariance journalière. "&Indicateurs!C4'
    wc["A1"].font = FONT_B
    head(wb_, 2, [""] + tickers)
    head(wc, 2, [""] + tickers)
    for i, ti in enumerate(tickers):
        r = 3 + i
        for sh in (wb_, wc):
            c = sh.cell(row=r, column=1, value=ti)
            c.font = FONT_B
        for j, tj in enumerate(tickers):
            col = get_column_letter(2 + j)
            wb_.cell(row=r, column=2 + j, value=float(cov_d.loc[ti, tj])).number_format = "0.000000"
            cell = wc.cell(row=r, column=2 + j, value=f'=IF(Indicateurs!$C$5,Indicateurs!$C$3*Base_cov_journaliere!{col}{r},"")')
            cell.number_format = "0.0000"
    for sh in (wb_, wc):
        sh.freeze_panes = "B3"
        sh.column_dimensions["A"].width = 8
        for j in range(2, N + 2):
            sh.column_dimensions[get_column_letter(j)].width = 9.5
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    wb.calculation.fullCalcOnLoad = True   # Excel computes the formulas when the file is opened
    wb.save(a.out)
    print("Créé :", a.out, f"| n initial = {a.n_days} | {N} actifs | période {period}")


if __name__ == "__main__":
    main()
