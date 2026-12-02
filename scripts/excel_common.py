"""Shared helpers for the two Excel builders (loading + styles). Run builders from the repo root."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill

# Windows consoles are often cp1252: force UTF-8 so printing "Σ", "→", "×" never crashes
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FONT = Font(name="Arial", size=10)
FONT_B = Font(name="Arial", size=10, bold=True)
FONT_H = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FONT_IN = Font(name="Arial", size=11, bold=True, color="0000FF")       # blue = user input
FILL_H = PatternFill("solid", fgColor="1F3864")
FILL_SYN = PatternFill("solid", fgColor="FFF2CC")                      # synthetic assets
FILL_BENCH = PatternFill("solid", fgColor="E7E6E6")                    # benchmark
FILL_IN = PatternFill("solid", fgColor="FFFF99")                       # input cell
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
SYNTH_NOTE = ("SYN1 et SYN2 sont des actifs SYNTHÉTIQUES (générés par modèle, non réels), présents dans portfolio_dataset "
              "(onglet Universe, data_source = SYNTHETIC). Ils sont surlignés en jaune ; ne pas les présenter comme des données de marché.")


def load_inputs():
    """returns (112 assets), benchmark (SPY), universe (indexed by ticker, with 'type' label)."""
    returns = pd.read_csv(ROOT / "data/processed/returns_daily.csv", index_col=0, parse_dates=True)
    bench = pd.read_csv(ROOT / "data/processed/benchmark_spy_daily.csv", index_col=0, parse_dates=True)
    uni = pd.read_csv(ROOT / "data/processed/universe.csv").set_index("ticker")
    if "data_source" not in uni.columns:
        uni["data_source"] = "real"
    uni["type"] = uni.apply(lambda r: "Benchmark" if r["role"] == "Benchmark"
                            else ("SYNTHÉTIQUE" if "SYNTH" in str(r["data_source"]).upper() else "Réel"), axis=1)
    missing = set(returns.columns) - set(uni.index)
    if missing:
        raise ValueError(f"tickers absents de universe.csv : {sorted(missing)}")
    return returns, bench, uni


def head(ws, row, values, col=1):
    for k, v in enumerate(values):
        c = ws.cell(row=row, column=col + k, value=v)
        c.font, c.fill, c.alignment = FONT_H, FILL_H, CENTER
