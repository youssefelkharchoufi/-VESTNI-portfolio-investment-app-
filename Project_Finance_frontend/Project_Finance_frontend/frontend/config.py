"""VESTNI design tokens (Dark & Light modes) and user-facing configuration."""
from __future__ import annotations

# ---- Theme Palettes (Dark & Light) -------------------------------------------
THEMES = {
    "dark": {
        "mode": "dark",
        "bg": "#0B1622",
        "surface": "#122234",
        "surface_alt": "#182C42",
        "surface_elev": "#1D344D",
        "sidebar_bg": "#08111B",
        "header_bg": "rgba(11, 22, 34, 0.88)",
        "gold": "#D4AF37",
        "gold_hi": "#E8D58A",
        "gold_tint": "rgba(212, 175, 55, 0.14)",
        "gold_border": "rgba(212, 175, 55, 0.44)",
        "text": "#F5F5F2",
        "text_2": "#AEB8C4",
        "text_muted": "#7F8E9F",
        "border": "#223850",
        "border_subtle": "#1A2D42",
        "positive": "#34C77B",
        "negative": "#E06C75",
        "warning": "#E8B84B",
        "info": "#6AA8E2",
        "color_a": "#6AA8E2",
        "color_b": "#D4AF37",
        "cta_bg": "linear-gradient(135deg, #D4AF37 0%, #E8D58A 100%)",
        "cta_text": "#0B1622",
        "hero_bg": "linear-gradient(135deg, #122234 0%, #182C42 100%)",
        "summary_bg": "linear-gradient(180deg, #182C42 0%, #122234 100%)",
        "shadow": "0 8px 24px rgba(3, 8, 15, 0.35)",
        "tooltip_bg": "#08111B",
        "grid_line": "#20344A",
        "allocation_palette": [
            "#D4AF37", "#6AA8E2", "#E8D58A", "#3B82A6", "#4DC492",
            "#B68D2C", "#89BCEB", "#7F95AD", "#C9A25E", "#537394",
        ],
    },
    "light": {
        "mode": "light",
        "bg": "#F4F5F7",
        "surface": "#FFFFFF",
        "surface_alt": "#EEF1F5",
        "surface_elev": "#F9FAFB",
        "sidebar_bg": "#E9EDF2",
        "header_bg": "rgba(244, 245, 247, 0.90)",
        "gold": "#9E7B16",
        "gold_hi": "#B88E1A",
        "gold_tint": "rgba(184, 142, 26, 0.12)",
        "gold_border": "rgba(158, 123, 22, 0.45)",
        "text": "#0F1E2E",
        "text_2": "#465668",
        "text_muted": "#6B7B8C",
        "border": "#D8DFE8",
        "border_subtle": "#E6EBF1",
        "positive": "#15804B",
        "negative": "#C03946",
        "warning": "#A66D00",
        "info": "#1E6091",
        "color_a": "#1E6091",
        "color_b": "#B58914",
        "cta_bg": "linear-gradient(135deg, #C9A227 0%, #DFBD52 100%)",
        "cta_text": "#0D1B2A",
        "hero_bg": "linear-gradient(135deg, #FFFFFF 0%, #EDF1F6 100%)",
        "summary_bg": "linear-gradient(180deg, #FFFFFF 0%, #F3F5F8 100%)",
        "shadow": "0 4px 16px rgba(15, 30, 46, 0.06)",
        "tooltip_bg": "#0F1E2E",
        "grid_line": "#E2E8F0",
        "allocation_palette": [
            "#B58914", "#1E6091", "#D4AF37", "#2B7A78", "#3A5A87",
            "#8A6B19", "#4F86B8", "#5E7184", "#C99E38", "#325270",
        ],
    },
}

DEFAULT_THEME = "dark"

# Legacy top-level defaults (kept for backwards compatibility)
BG_PRIMARY = THEMES["dark"]["bg"]
SURFACE_DARK = THEMES["dark"]["surface"]
SURFACE_ALT = THEMES["dark"]["surface_alt"]
SURFACE_ELEVATED = THEMES["dark"]["surface_elev"]
GOLD = THEMES["dark"]["gold"]
GOLD_LIGHT = THEMES["dark"]["gold_hi"]
GOLD_MUTED = "#A68526"
TEXT_PRIMARY = THEMES["dark"]["text"]
TEXT_SECONDARY = THEMES["dark"]["text_2"]
TEXT_MUTED = THEMES["dark"]["text_muted"]
BORDER = THEMES["dark"]["border"]
BORDER_SUBTLE = THEMES["dark"]["border_subtle"]
POSITIVE = THEMES["dark"]["positive"]
NEGATIVE = THEMES["dark"]["negative"]
WARNING = THEMES["dark"]["warning"]
INFO = THEMES["dark"]["info"]
COLOR_A = THEMES["dark"]["color_a"]
COLOR_B = THEMES["dark"]["color_b"]
ALLOCATION_PALETTE = THEMES["dark"]["allocation_palette"]


def palette(mode: str = DEFAULT_THEME) -> dict:
    return THEMES.get(mode, THEMES[DEFAULT_THEME])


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
