"""Design tokens and user-facing configuration (no financial calculations)."""
from __future__ import annotations

# ---- Royal Navy & Gold palette ------------------------------------------------
NAVY = "#0B1930"
NAVY_2 = "#14243C"
NAVY_CARD = "#172943"
GOLD = "#C5A45D"
GOLD_HI = "#D8B96E"
IVORY = "#F5F3EE"
WHITE = "#FFFFFF"
BORDER = "#E5E0D5"
TEXT = "#14243C"
TEXT_2 = "#737C88"
POSITIVE = "#25845A"
NEGATIVE = "#C45151"

# Portfolio identity colours used in every chart: A = navy, B = gold.
COLOR_A = NAVY
COLOR_B = GOLD

# Ranked allocation palette (navy -> gold ramp, then neutrals).
ALLOCATION_PALETTE = [
    "#0B1930", "#1F3A63", "#3A5A87", "#6B84A8", "#A3B2C6",
    "#C5A45D", "#D8B96E", "#A8873F", "#8A8F98", "#BFC3C9",
]

# ---- Risk tolerance -> lambda ---------------------------------------------------
# Objective (model.py): max  w'mu - lambda * w'Sigma w.
# Both mu and Sigma are horizon quantities and scale (approximately) linearly with
# the horizon, so the return/variance trade-off for a given lambda does not change
# with the horizon: one lambda per profile, independent of the horizon.
#
# Calibration (relaxed problem without cardinality, box [0, 0.30], real Team 3
# estimates, horizons 10-120): lambda = 1 gives a concentrated, return-seeking
# portfolio (about 4 names at the 30 % cap; this is the existing app.py default);
# lambda = 5 sits mid-frontier (volatility roughly halfway between the extremes);
# lambda = 20 is on the minimum-variance plateau (volatility within ~2 % of the
# floor reached at lambda = 100).  Beyond 20 the optimum barely moves.
RISK_PROFILES = {
    "Low": {
        "label": "Low risk tolerance",
        "lambda": 20.0,
        "summary": "Prioritises low variance. Close to the minimum-variance portfolio.",
    },
    "Medium": {
        "label": "Medium risk tolerance",
        "lambda": 5.0,
        "summary": "Balances expected return and variance.",
    },
    "High": {
        "label": "High risk tolerance",
        "lambda": 1.0,
        "summary": "Accepts more variance for higher expected return.",
    },
}
RISK_ORDER = ["Low", "Medium", "High"]

# ---- Horizons -------------------------------------------------------------------
# Fallback only, used if the ML module cannot report its validated horizons.
# (Team 4: training grid 10,20,30,40,60,80,100,120 + interpolation grid
# 15,25,50,70,90,110; supported range 10-120 trading days.)
FALLBACK_HORIZONS = [10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
DEFAULT_HORIZON = 20

# ---- Capital ----------------------------------------------------------------------
CURRENCY_CODE = "USD"
CURRENCY_SYMBOL = "$"
DEFAULT_CAPITAL = 100_000.0
MAX_CAPITAL = 1e12

# ---- Comparison evaluation windows (trading days; None = full history) ------------
EVALUATION_WINDOWS = {
    "Last 3 months (63 days)": 63,
    "Last 6 months (126 days)": 126,
    "Last year (252 days)": 252,
    "Last 3 years (756 days)": 756,
    "Last 5 years (1,260 days)": 1260,
    "Full history": None,
}
DEFAULT_WINDOW = "Last year (252 days)"

METRIC_LABELS = {
    "realized_return": "Realized return (cumulative)",
    "realized_volatility": "Realized volatility (annualized)",
    "sharpe_ratio": "Sharpe ratio (annualized, rf = 0)",
    "max_drawdown": "Maximum drawdown",
    "var_95": "VaR 95% (daily)",
    "cvar_95": "CVaR 95% (daily)",
}
METRIC_KIND = {
    "realized_return": "pct",
    "realized_volatility": "pct",
    "sharpe_ratio": "ratio",
    "max_drawdown": "pct",
    "var_95": "pct",
    "cvar_95": "pct",
}
