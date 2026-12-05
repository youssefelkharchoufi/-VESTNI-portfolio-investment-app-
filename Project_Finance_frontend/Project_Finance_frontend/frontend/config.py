"""VESTNI design tokens and user-facing configuration (no financial calculations)."""
from __future__ import annotations

# ---- VESTNI Dark Wealth-Management Palette ------------------------------------
BG_PRIMARY = "#0D1B2A"
SURFACE_DARK = "#142638"
SURFACE_ALT = "#1B3044"
SURFACE_ELEVATED = "#20374E"
GOLD = "#D4AF37"
GOLD_LIGHT = "#E8D58A"
GOLD_MUTED = "#A68526"
TEXT_PRIMARY = "#F5F5F2"
TEXT_SECONDARY = "#AEB8C4"
TEXT_MUTED = "#7E8C9B"
BORDER = "#243A52"
BORDER_SUBTLE = "#1D3247"
BORDER_GOLD = "rgba(212, 175, 55, 0.35)"

POSITIVE = "#34C77B"
NEGATIVE = "#E06C75"
WARNING = "#E8B84B"
INFO = "#6AA8E2"

# Portfolio identity colours used across comparison & charts.
# Portfolio A = cool institutional steel-blue; Portfolio B = VESTNI gold.
COLOR_A = "#6AA8E2"
COLOR_B = "#D4AF37"

# Ranked allocation palette tailored for dark #142638 surfaces.
ALLOCATION_PALETTE = [
    "#D4AF37",
    "#6AA8E2",
    "#E8D58A",
    "#3B82A6",
    "#4DC492",
    "#B68D2C",
    "#89BCEB",
    "#7F95AD",
    "#C9A25E",
    "#537394",
]

# ---- Risk tolerance -> lambda (PRESERVED EXACT MAPPING) -----------------------
RISK_PROFILES = {
    "Low": {
        "label": "Low",
        "title": "Low Risk Tolerance",
        "lambda": 20.0,
        "summary": "Prioritizes stability and lower variance, close to minimum-variance.",
    },
    "Medium": {
        "label": "Medium",
        "title": "Medium Risk Tolerance",
        "lambda": 5.0,
        "summary": "Balances expected return and portfolio variance.",
    },
    "High": {
        "label": "High",
        "title": "High Risk Tolerance",
        "lambda": 1.0,
        "summary": "Accepts higher variance in pursuit of higher expected return.",
    },
}
RISK_ORDER = ["Low", "Medium", "High"]

# ---- Horizons -----------------------------------------------------------------
# Fallback only, used if the ML module cannot report its validated horizons.
FALLBACK_HORIZONS = [10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
DEFAULT_HORIZON = 20

# ---- Capital ------------------------------------------------------------------
CURRENCY_CODE = "USD"
CURRENCY_SYMBOL = "$"
DEFAULT_CAPITAL = 100_000.0
MAX_CAPITAL = 1e12
CAPITAL_PRESETS = [25_000.0, 100_000.0, 250_000.0, 1_000_000.0]

# ---- Comparison evaluation windows (trading days; None = full history) --------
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
