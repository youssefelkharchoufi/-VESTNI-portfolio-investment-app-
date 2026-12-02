# Portfolio Investment App – Module Statistiques (équipe 3)

Données : `data/processed/returns_daily.csv` (**112 actifs** = 110 actions réelles + **SYN1, SYN2 synthétiques**, SPY à part) et `universe.csv` (secteurs, colonne `data_source`).
Attention : **SYN1 et SYN2 ne sont pas des données de marché** (générées par modèle dans `portfolio_dataset`) ; ils sont toujours signalés en jaune dans les Excel et en losange noir dans les graphiques.
`data/raw/`, `data/processed/` et `results/` ne sont pas versionnés (voir `.gitignore`) : pour tout régénérer, placer `portfolio_dataset.xlsx` dans `data/raw/` puis lancer les commandes ci-dessous.

```
pip install -r requirements.txt
python scripts/export_returns.py --xlsx data/raw/portfolio_dataset.xlsx   # une seule fois
python scripts/demo_statistics.py --out-dir results/full_sample           # CSV, toute la période (n = 20 j)
python scripts/demo_statistics.py --window 1260 --out-dir results/window_1260   # CSV, 5 dernières années
python scripts/build_excel_synthese.py        # Excel 1 -> results/excel/1_synthese_globale.xlsx
python scripts/build_excel_indicateurs.py     # Excel 2 -> results/excel/2_indicateurs_n_jours.xlsx
python scripts/make_summary.py                # 4 graphiques PNG -> results/synthese/
python scripts/show_sorted_volatility.py      # actifs triés par volatilité décroissante -> terminal + results/volatilite_triee_n20.csv
python scripts/check_outputs.py               # contrôle anti-erreur des 2 Excel (20 contrôles)
python -m pytest -v                           # 53 tests
```
(Sous Windows/VS Code : ouvrir le dossier du dépôt, terminal intégré à la racine ; remplacer `python` par `py` si besoin.)

## Changer n (nombre de jours de bourse, 20 par défaut)
- **Excel 2** : feuille `Indicateurs`, cellule jaune **C3** (entier de 1 à 1260). Tout se recalcule (rendement et volatilité sur n jours, vecteur trié, covariance `Covariance_n`). n invalide (texte, 0, décimal, > 1260, vide) : message en C4 et résultats vides, sans erreur Excel.
- **Code** : `from src.statistics import compute_n_day_indicators; compute_n_day_indicators(returns, n_days=60)`. Valeur par défaut : `DEFAULT_N_DAYS = 20` dans `src/statistics/indicators.py`.
- **Scripts** : `python scripts/build_excel_synthese.py --n-days 60` ; `python scripts/build_excel_indicateurs.py --n-days 60` (valeur initiale de C3) ; `python scripts/demo_statistics.py --horizon 60 --out-dir ...`.

Convention : rendement(n) = n × moyenne journalière ; volatilité(n) = √n × écart-type (n−1) ; covariance(n) = n × covariance journalière (hypothèse i.i.d., approximation).
Interface pour les autres équipes : `docs/statistics_interface.md`. Les matrices complètes restent en CSV (`results/full_sample/`, `results/window_1260/`) pour les autres modules.
