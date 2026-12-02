"""Contrôle anti-erreur des deux Excel (lecture seule) : erreurs de formule, noms/dimensions, concordance Python/Excel.

Usage (racine du dépôt) :  python scripts/check_outputs.py [--excel1 PATH] [--excel2 PATH]
Les fichiers doivent contenir les valeurs calculées (ouverts + enregistrés dans Excel/LibreOffice, ou livrés tels quels).
Code de sortie 0 = tout est OK.
"""
import argparse
import sys

import numpy as np
import openpyxl

from excel_common import ROOT, load_inputs
from src.statistics import calculate_correlation, compute_n_day_indicators, validate_n_days

ERRORS = ("#REF!", "#NAME?", "#VALUE!", "#N/A", "#DIV/0!", "#NUM!", "#NULL!")
results: list[tuple[bool, str]] = []


def ok(cond: bool, msg: str) -> None:
    results.append((bool(cond), msg))


def scan(path):
    """Return (n_formulas, n_uncached, error cells) of a workbook."""
    wf = openpyxl.load_workbook(path)
    wv = openpyxl.load_workbook(path, data_only=True)
    nf = nu = 0
    errs = []
    for ws in wf.worksheets:
        vs = wv[ws.title]
        for row in ws.iter_rows():
            for c in row:
                v = vs[c.coordinate].value
                if isinstance(c.value, str) and c.value.startswith("="):
                    nf += 1
                    if v is None:
                        nu += 1
                if isinstance(v, str) and v.strip() in ERRORS:
                    errs.append(f"{ws.title}!{c.coordinate}={v}")
    return nf, nu, errs, wv


def mat(ws, n, r0=2, c0=2):
    return np.array([[ws.cell(row=r0 + i, column=c0 + j).value for j in range(n)] for i in range(n)], dtype=float)


def check1(path):
    returns, bench, uni = load_inputs()
    tick, N = list(returns.columns), returns.shape[1]
    nf, nu, errs, wv = scan(path)
    ok(not errs, f"Excel 1 : aucune erreur de formule ({nf} formules ; {len(errs)} erreur(s) {errs[:3]})")
    if nf and nu == nf:
        ok(True, "Excel 1 : INFO formules pas encore calculées (fichier jamais ouvert dans Excel) : valeurs de formules non vérifiables ici ; "
                 "elles se calculent à l'ouverture dans Excel")
    else:
        ok(nu == 0, f"Excel 1 : toutes les formules ont une valeur calculée ({nu} sans valeur)")
    ws = wv["Synthese"]
    ok(ws.max_row == N + 2, f"Excel 1 : Synthese = {ws.max_row} lignes (attendu {N + 2} = {N} actifs + SPY + en-tête)")
    names = [ws.cell(row=r, column=1).value for r in range(2, ws.max_row + 1)]
    ok(names == tick + ["SPY"], "Excel 1 : tickers de Synthese = 112 actifs du dataset (même ordre) + SPY")
    e = compute_n_day_indicators(returns, 20)
    mu = np.array([ws.cell(row=r, column=6).value for r in range(2, N + 2)], dtype=float)
    sd = np.array([ws.cell(row=r, column=7).value for r in range(2, N + 2)], dtype=float)
    ok(np.abs(mu - e.expected_return.to_numpy()).max() < 1e-12 and np.abs(sd - e.volatility.to_numpy()).max() < 1e-12,
       f"Excel 1 : rendement/volatilité 20j = Python (écart max {max(np.abs(mu - e.expected_return.to_numpy()).max(), np.abs(sd - e.volatility.to_numpy()).max()):.1e})")
    syn = [ws.cell(row=r, column=1).value for r in range(2, N + 2) if ws.cell(row=r, column=5).value == "SYNTHÉTIQUE"]
    ok(sorted(syn) == sorted(uni.index[uni["type"] == "SYNTHÉTIQUE"]), f"Excel 1 : actifs synthétiques signalés = {syn}")
    for name, ref in (("Covariance", e.covariance.to_numpy()), ("Correlation", calculate_correlation(returns).to_numpy())):
        w = wv[name]
        M = mat(w, N)
        hdr = [w.cell(row=1, column=2 + j).value for j in range(N)]
        ok(hdr == tick and [w.cell(row=2 + i, column=1).value for i in range(N)] == tick and w.max_row == N + 1 and w.max_column == N + 1,
           f"Excel 1 : {name} {N}×{N}, tickers lignes/colonnes = dataset")
        ok(np.abs(M - ref).max() < 1e-12 and np.abs(M - M.T).max() == 0, f"Excel 1 : {name} = Python (écart {np.abs(M - ref).max():.1e}), symétrique")
    ok(np.linalg.eigvalsh(mat(wv['Covariance'], N)).min() > 0, "Excel 1 : covariance définie positive")


def check2(path):
    returns, _, uni = load_inputs()
    tick, N = list(returns.columns), returns.shape[1]
    nf, nu, errs, wv = scan(path)
    ok(not errs, f"Excel 2 : aucune erreur de formule ({nf} formules ; {len(errs)} erreur(s) {errs[:3]})")
    ws = wv["Indicateurs"]
    ok(ws.max_row == N + 7 and [ws.cell(row=r, column=1).value for r in range(8, N + 8)] == tick, "Excel 2 : 112 tickers = dataset")
    if nf and nu == nf:   # formulas never calculated (file written by openpyxl, not yet opened in Excel)
        x = returns.to_numpy()
        n0 = ws["C3"].value
        try:
            validate_n_days(n0)
            good = True
        except ValueError:
            good = False
        ok(good, f"Excel 2 : cellule n (C3) = {n0!r} valide")
        d = max(np.abs(np.array([ws.cell(row=r, column=4).value for r in range(8, N + 8)], dtype=float) - x.mean(0)).max(),
                np.abs(np.array([ws.cell(row=r, column=5).value for r in range(8, N + 8)], dtype=float) - x.std(0, ddof=1)).max())
        ok(d < 1e-12, f"Excel 2 : bases journalières (moyenne, écart-type) = numpy indépendant (écart max {d:.1e})")
        bc = mat(wv["Base_cov_journaliere"], N, 3, 2)
        ok(np.abs(bc - np.cov(x.T)).max() < 1e-12, f"Excel 2 : base de covariance journalière = numpy (écart {np.abs(bc - np.cov(x.T)).max():.1e})")
        ok(True, "Excel 2 : INFO formules pas encore calculées : ouvrir le fichier dans Excel pour voir les résultats (recalcul automatique)")
        return
    if ws["C5"].value:   # when n is invalid, formulas return "" (stored as empty): that is expected
        ok(nu == 0, f"Excel 2 : toutes les formules ont une valeur calculée ({nu} sans valeur)")
    n, valid, status = ws["C3"].value, ws["C5"].value, ws["C4"].value
    vt, cv = wv["Volatilite_triee"], wv["Covariance_n"]
    if not valid:
        ok(str(status).startswith("n invalide"), f"Excel 2 : n = {n!r} invalide → message : {status!r}")
        empty = all(ws.cell(row=r, column=c).value in (None, "") for r in range(8, N + 8) for c in (6, 7)) \
            and all(vt.cell(row=r, column=c).value in (None, "") for r in range(4, N + 4) for c in (2, 3)) \
            and all(cv.cell(row=r, column=c).value in (None, "") for r in range(3, N + 3) for c in range(2, N + 2))
        ok(empty, "Excel 2 : n invalide → rendements, vecteurs et covariance vides (aucune erreur Excel)")
        return
    e = compute_n_day_indicators(returns, int(n))
    mu = np.array([ws.cell(row=r, column=6).value for r in range(8, N + 8)], dtype=float)
    sd = np.array([ws.cell(row=r, column=7).value for r in range(8, N + 8)], dtype=float)
    d = max(np.abs(mu - e.expected_return.to_numpy()).max(), np.abs(sd - e.volatility.to_numpy()).max())
    ok(d < 1e-12, f"Excel 2 (n = {int(n)}) : rendement et volatilité = Python (écart max {d:.1e})")
    srt = [vt.cell(row=r, column=2).value for r in range(4, N + 4)]
    sv = np.array([vt.cell(row=r, column=3).value for r in range(4, N + 4)], dtype=float)
    ok(srt == e.sorted_assets and np.abs(sv - e.sorted_volatility.to_numpy()).max() < 1e-12 and (np.diff(sv) < 0).all(),
       f"Excel 2 : vecteur trié (décroissant) = Python ; 1er = {srt[0]} {sv[0]:.2%}, dernier = {srt[-1]} {sv[-1]:.2%}")
    ok(sorted(srt) == sorted(tick), "Excel 2 : le vecteur trié contient exactement les 112 actifs, sans doublon")
    C = mat(cv, N, 3, 2)
    x = returns.to_numpy()   # independent numpy computation (not src/statistics)
    dn = max(np.abs(mu - x.mean(0) * int(n)).max(), np.abs(sd - x.std(0, ddof=1) * np.sqrt(int(n))).max(),
             np.abs(C_ := mat(cv, N, 3, 2)) .max() * 0 + np.abs(C_ - np.cov(x.T) * int(n)).max())
    ok(dn < 1e-12, f"Excel 2 : concordance avec un calcul numpy indépendant (écart max {dn:.1e})")
    ok(np.abs(C - e.covariance.to_numpy()).max() < 1e-12 and cv.max_row == N + 2 and cv.max_column == N + 1,
       f"Excel 2 : Covariance_n {N}×{N} = Python (écart {np.abs(C - e.covariance.to_numpy()).max():.1e})")
    ok(np.abs(np.diag(C) - sd ** 2).max() < 1e-12, "Excel 2 : diag(Σ_n) = volatilité_n²")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel1", default=str(ROOT / "results/excel/1_synthese_globale.xlsx"))
    ap.add_argument("--excel2", default=str(ROOT / "results/excel/2_indicateurs_n_jours.xlsx"))
    a = ap.parse_args()
    check1(a.excel1)
    check2(a.excel2)
    for good, msg in results:
        print(("OK     " if good else "ÉCHEC  ") + msg)
    bad = sum(not g for g, _ in results)
    print(f"\n{len(results) - bad}/{len(results)} contrôles réussis")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
