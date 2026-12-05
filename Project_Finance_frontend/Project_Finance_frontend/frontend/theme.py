"""VESTNI dark wealth-management theme, CSS tokens, and version-safe helpers."""
from __future__ import annotations

import base64
import inspect
from functools import lru_cache
from pathlib import Path

import streamlit as st

from . import config as C

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.svg"


@lru_cache(maxsize=1)
def logo_data_uri() -> str:
    """Base64 data URI for the official VESTNI SVG logo."""
    raw = LOGO_PATH.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _version() -> tuple:
    parts = []
    for p in st.__version__.split(".")[:2]:
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def stretch(fn) -> dict:
    """Keyword arguments making an element fill its container on any Streamlit version."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        params = {}
    if params and "use_container_width" not in params and "width" in params:
        return {"width": "stretch"}
    if _version() >= (1, 50):
        return {"width": "stretch"}
    return {"use_container_width": True}


CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600;8..60,700&display=swap');

:root {{
    --v-bg: {C.BG_PRIMARY};
    --v-surface: {C.SURFACE_DARK};
    --v-surface-alt: {C.SURFACE_ALT};
    --v-surface-elev: {C.SURFACE_ELEVATED};
    --v-gold: {C.GOLD};
    --v-gold-hi: {C.GOLD_LIGHT};
    --v-text: {C.TEXT_PRIMARY};
    --v-text-2: {C.TEXT_SECONDARY};
    --v-text-muted: {C.TEXT_MUTED};
    --v-border: {C.BORDER};
    --v-pos: {C.POSITIVE};
    --v-neg: {C.NEGATIVE};
    --v-info: {C.INFO};
}}

html, body, .stApp, .stMarkdown, p, li, input, textarea, select {{
    font-family: 'IBM Plex Sans', 'Segoe UI', system-ui, -apple-system, sans-serif;
    color: var(--v-text);
}}

[data-testid="stIconMaterial"] {{
    font-family: 'Material Symbols Rounded' !important;
    font-weight: normal !important;
    font-style: normal !important;
    line-height: 1 !important;
    flex-shrink: 0;
}}

.stApp {{
    background: var(--v-bg);
}}

/* Clear Streamlit's fixed top header bar so brand header & logo are never clipped */
.block-container {{
    padding-top: 3.4rem;
    padding-bottom: 3.5rem;
    padding-left: 2.2rem;
    padding-right: 2.2rem;
    max-width: 1200px;
}}

/* Subtle top header bar (preserves sidebar expand/collapse button on all viewports) */
header[data-testid="stHeader"] {{
    background: rgba(13, 27, 42, 0.9);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid {C.BORDER_SUBTLE};
}}

[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"] button {{
    color: {C.TEXT_SECONDARY} !important;
}}

/* Hide Streamlit deploy/footer chrome cleanly without breaking sidebar toggle */
footer,
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{
    display: none !important;
}}

/* ---- Compact Persistent Sidebar ---- */
section[data-testid="stSidebar"] {{
    background: #091420;
    border-right: 1px solid {C.BORDER};
    width: 248px !important;
    min-width: 236px !important;
    max-width: 260px !important;
}}

section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
    padding-top: 1.05rem;
    padding-left: 0.95rem;
    padding-right: 0.95rem;
}}

.v-sb-brand {{
    display: flex;
    align-items: center;
    gap: 0.72rem;
    padding: 0.3rem 0.15rem 0.95rem 0.15rem;
    margin-bottom: 0.9rem;
    border-bottom: 1px solid {C.BORDER};
}}

.v-sb-logo {{
    width: 34px;
    height: 34px;
    border-radius: 9px;
    display: block;
    flex-shrink: 0;
    box-shadow: 0 0 0 1px rgba(212, 175, 55, 0.3);
}}

.v-sb-name {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.15rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: {C.TEXT_PRIMARY};
    line-height: 1.1;
}}

.v-sb-tag {{
    font-size: 0.62rem;
    font-weight: 500;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: {C.GOLD};
    margin-top: 0.16rem;
    white-space: nowrap;
}}

.v-sb-section {{
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: {C.TEXT_MUTED};
    padding: 0 0.2rem 0.55rem 0.2rem;
}}

/* Sidebar navigation buttons */
section[data-testid="stSidebar"] button {{
    justify-content: flex-start !important;
    text-align: left !important;
    gap: 0.55rem !important;
    padding: 0.6rem 0.82rem !important;
    border-radius: 8px !important;
    font-size: 0.88rem !important;
    margin-bottom: 0.2rem !important;
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}}

section[data-testid="stSidebar"] button > div {{
    display: flex;
    align-items: center;
    gap: 0.55rem;
}}

/* Active sidebar page */
section[data-testid="stSidebar"] button[kind="primary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {{
    background: rgba(212, 175, 55, 0.14) !important;
    color: {C.GOLD_LIGHT} !important;
    border: 1px solid rgba(212, 175, 55, 0.48) !important;
    box-shadow: inset 3px 0 0 {C.GOLD} !important;
    font-weight: 600 !important;
}}

section[data-testid="stSidebar"] button[kind="primary"]:hover,
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:hover {{
    background: rgba(212, 175, 55, 0.18) !important;
    filter: none !important;
}}

/* Inactive available sidebar page */
section[data-testid="stSidebar"] button[kind="secondary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {{
    background: transparent !important;
    color: {C.TEXT_SECONDARY} !important;
    border: 1px solid transparent !important;
    font-weight: 500 !important;
}}

section[data-testid="stSidebar"] button[kind="secondary"]:hover:not(:disabled),
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
    background: {C.SURFACE_DARK} !important;
    color: {C.TEXT_PRIMARY} !important;
    border-color: {C.BORDER} !important;
}}

/* Unavailable sidebar page (before generation) */
section[data-testid="stSidebar"] button:disabled {{
    background: transparent !important;
    color: rgba(126, 140, 155, 0.42) !important;
    border-color: transparent !important;
    cursor: not-allowed !important;
}}

/* Typography */
h1, h2, h3 {{
    font-family: 'Source Serif 4', Georgia, serif;
    color: var(--v-text);
    letter-spacing: -0.015em;
}}

h1 {{ font-weight: 600; font-size: clamp(1.7rem, 2.8vw, 2.3rem); line-height: 1.15; }}
h2 {{ font-weight: 600; font-size: clamp(1.22rem, 1.9vw, 1.5rem); margin-top: 1.45rem; margin-bottom: 0.5rem; }}
h3 {{ font-weight: 600; font-size: 1.06rem; }}
p, li {{ line-height: 1.55; color: var(--v-text-2); }}
.v-num {{ font-variant-numeric: tabular-nums lining-nums; }}

/* Brand Header Bar inside main area */
.v-brand-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
    padding: 0.25rem 0 1.1rem 0;
    margin-bottom: 1.25rem;
    border-bottom: 1px solid {C.BORDER};
    overflow: visible;
}}

.v-brand-left {{
    display: flex;
    align-items: center;
    gap: 0.85rem;
    min-width: 0;
}}

.v-brand-logo {{
    width: 42px;
    height: 42px;
    border-radius: 11px;
    display: block;
    flex-shrink: 0;
    box-shadow: 0 0 0 1px rgba(212, 175, 55, 0.28);
}}

.v-brand-text {{
    min-width: 0;
}}

.v-brand-name {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.4rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: {C.TEXT_PRIMARY};
    line-height: 1.12;
}}

.v-brand-tag {{
    font-size: 0.76rem;
    font-weight: 500;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: {C.GOLD};
    margin-top: 0.16rem;
}}

.v-status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.85rem;
    border-radius: 999px;
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    color: {C.TEXT_SECONDARY};
    font-size: 0.81rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums lining-nums;
    max-width: 100%;
}}

.v-status-pill.active {{
    border-color: rgba(212, 175, 55, 0.45);
    color: {C.GOLD_LIGHT};
}}

.v-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: {C.TEXT_MUTED};
    flex-shrink: 0;
}}

.v-status-pill.active .v-dot {{
    background: {C.GOLD};
}}

/* Hero */
.v-hero {{
    background: linear-gradient(135deg, {C.SURFACE_DARK} 0%, {C.SURFACE_ALT} 100%);
    border: 1px solid {C.BORDER};
    border-left: 3px solid {C.GOLD};
    border-radius: 10px;
    padding: 1.9rem 2.15rem;
    margin-bottom: 1.45rem;
}}

.v-eyebrow {{
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: {C.GOLD};
    margin-bottom: 0.5rem;
}}

.v-hero h1 {{
    color: {C.TEXT_PRIMARY};
    margin: 0 0 0.6rem 0;
    font-size: clamp(1.8rem, 3vw, 2.4rem);
}}

.v-hero p {{
    color: {C.TEXT_SECONDARY};
    font-size: 1.01rem;
    max-width: 58ch;
    margin: 0 0 1.1rem 0;
}}

.v-hero-meta {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
}}

.v-chip {{
    display: inline-flex;
    align-items: center;
    padding: 0.3rem 0.7rem;
    border-radius: 6px;
    background: rgba(13, 27, 42, 0.65);
    border: 1px solid {C.BORDER};
    color: {C.TEXT_SECONDARY};
    font-size: 0.79rem;
    font-weight: 500;
}}

/* Section Headers */
.v-page-head {{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
    margin-bottom: 0.75rem;
}}

.v-id {{
    display: flex;
    align-items: center;
    gap: 0.85rem;
}}

.v-id-bar {{
    width: 4px;
    height: 2.6rem;
    border-radius: 4px;
    flex-shrink: 0;
}}

.v-id-title {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: clamp(1.5rem, 2.4vw, 2rem);
    font-weight: 600;
    color: {C.TEXT_PRIMARY};
    line-height: 1.15;
}}

.v-id-sub {{
    color: {C.TEXT_SECONDARY};
    font-size: 0.92rem;
    margin-top: 0.2rem;
}}

.v-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.36rem 0.78rem;
    border-radius: 6px;
    font-size: 0.79rem;
    font-weight: 600;
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    color: {C.TEXT_SECONDARY};
}}

.v-badge.ok {{
    border-color: rgba(52, 199, 123, 0.4);
    color: {C.POSITIVE};
    background: rgba(52, 199, 123, 0.08);
}}

.v-badge.warn {{
    border-color: rgba(232, 184, 75, 0.45);
    color: {C.WARNING};
    background: rgba(232, 184, 75, 0.08);
}}

.v-badge.err {{
    border-color: rgba(224, 108, 117, 0.45);
    color: {C.NEGATIVE};
    background: rgba(224, 108, 117, 0.08);
}}

/* Config Context Bar */
.v-context-bar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem 1.35rem;
    padding: 0.68rem 1rem;
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    border-radius: 8px;
    margin-bottom: 1.2rem;
    font-size: 0.85rem;
    color: {C.TEXT_SECONDARY};
    font-variant-numeric: tabular-nums lining-nums;
}}

.v-context-bar strong {{
    color: {C.TEXT_PRIMARY};
    font-weight: 600;
}}

.v-context-tag {{
    color: {C.GOLD};
    font-weight: 600;
    text-transform: uppercase;
    font-size: 0.72rem;
    letter-spacing: 0.1em;
}}

/* KPI Cards */
.v-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(205px, 1fr));
    gap: 0.85rem;
    margin-bottom: 0.25rem;
}}

.v-kpi {{
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    border-radius: 10px;
    padding: 1rem 1.15rem;
    height: 100%;
    min-width: 0;
    transition: border-color 0.15s ease;
}}

.v-kpi.accent-gold {{ border-top: 2px solid {C.GOLD}; }}
.v-kpi.accent-blue {{ border-top: 2px solid {C.INFO}; }}
.v-kpi.accent-pos {{ border-top: 2px solid {C.POSITIVE}; }}
.v-kpi.accent-neg {{ border-top: 2px solid {C.NEGATIVE}; }}

.v-kpi-label {{
    color: {C.TEXT_SECONDARY};
    font-size: 0.79rem;
    font-weight: 500;
    letter-spacing: 0.02em;
    margin-bottom: 0.35rem;
}}

.v-kpi-value {{
    font-size: clamp(1.25rem, 2vw, 1.65rem);
    font-weight: 600;
    color: {C.TEXT_PRIMARY};
    font-variant-numeric: tabular-nums lining-nums;
    line-height: 1.2;
}}

.v-kpi.pos .v-kpi-value {{ color: {C.POSITIVE}; }}
.v-kpi.neg .v-kpi-value {{ color: {C.NEGATIVE}; }}
.v-kpi.gold .v-kpi-value {{ color: {C.GOLD_LIGHT}; }}

.v-kpi-sub {{
    color: {C.TEXT_MUTED};
    font-size: 0.77rem;
    margin-top: 0.3rem;
    line-height: 1.35;
}}

/* Secondary Strip */
.v-substrip {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
    gap: 0.75rem;
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    border-radius: 8px;
    padding: 0.85rem 1.1rem;
    margin: 0.85rem 0 1.35rem 0;
}}

.v-submetric .lbl {{
    font-size: 0.74rem;
    color: {C.TEXT_MUTED};
    margin-bottom: 0.15rem;
}}

.v-submetric .val {{
    font-size: 0.94rem;
    font-weight: 600;
    color: {C.TEXT_PRIMARY};
    font-variant-numeric: tabular-nums lining-nums;
}}

/* Summary Profile Card on Home */
.v-summary-panel {{
    background: linear-gradient(180deg, {C.SURFACE_ALT} 0%, {C.SURFACE_DARK} 100%);
    border: 1px solid {C.BORDER};
    border-top: 2px solid {C.GOLD};
    border-radius: 10px;
    padding: 1.3rem 1.35rem;
    margin-bottom: 0.9rem;
}}

.v-summary-title {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.12rem;
    font-weight: 600;
    color: {C.TEXT_PRIMARY};
    margin-bottom: 0.85rem;
}}

.v-summary-row {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.75rem;
    padding: 0.56rem 0;
    border-bottom: 1px solid {C.BORDER_SUBTLE};
    font-size: 0.89rem;
}}

.v-summary-row:last-child {{
    border-bottom: none;
    padding-bottom: 0;
}}

.v-summary-row .k {{ color: {C.TEXT_SECONDARY}; }}
.v-summary-row .v {{
    color: {C.TEXT_PRIMARY};
    font-weight: 600;
    text-align: right;
    font-variant-numeric: tabular-nums lining-nums;
}}
.v-summary-row .v.gold {{ color: {C.GOLD_LIGHT}; }}

/* Comparison Delta Cards */
.v-cmp-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
    gap: 0.85rem;
    margin-bottom: 1.15rem;
}}

.v-cmp-card {{
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    border-radius: 10px;
    padding: 0.95rem 1.05rem;
    height: 100%;
    min-width: 0;
    overflow: hidden;
}}

.v-cmp-title {{
    font-size: 0.79rem;
    font-weight: 500;
    color: {C.TEXT_SECONDARY};
    margin-bottom: 0.6rem;
}}

.v-cmp-pair {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.55rem;
}}

.v-cmp-side {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background: rgba(13, 27, 42, 0.55);
    border: 1px solid {C.BORDER_SUBTLE};
    border-radius: 7px;
    padding: 0.52rem 0.6rem;
    min-width: 0;
}}

.v-cmp-side .tag {{
    font-size: 0.71rem;
    font-weight: 600;
    margin-bottom: 0.22rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}

.v-cmp-side .tag.a {{ color: {C.COLOR_A}; }}
.v-cmp-side .tag.b {{ color: {C.COLOR_B}; }}

.v-cmp-side .num {{
    font-size: 1.06rem;
    font-weight: 600;
    color: {C.TEXT_PRIMARY};
    font-variant-numeric: tabular-nums lining-nums;
}}

.v-cmp-delta {{
    margin-top: 0.52rem;
    font-size: 0.77rem;
    color: {C.TEXT_MUTED};
    font-variant-numeric: tabular-nums lining-nums;
}}

/* Notices & Insight Cards */
.v-notice {{
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    border-left: 3px solid {C.GOLD};
    border-radius: 8px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0 0.85rem 0;
    font-size: 0.89rem;
    color: {C.TEXT_SECONDARY};
    line-height: 1.5;
}}

.v-notice strong {{ color: {C.TEXT_PRIMARY}; font-weight: 600; }}
.v-notice.error {{ border-left-color: {C.NEGATIVE}; background: rgba(224, 108, 117, 0.06); }}
.v-notice.ok {{ border-left-color: {C.POSITIVE}; background: rgba(52, 199, 123, 0.06); }}
.v-notice.info {{ border-left-color: {C.INFO}; }}
.v-notice.warn {{ border-left-color: {C.WARNING}; background: rgba(232, 184, 75, 0.05); }}

.v-insight-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.85rem;
    margin: 0.75rem 0 1.25rem 0;
}}

.v-insight {{
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER};
    border-radius: 9px;
    padding: 0.95rem 1.05rem;
}}

.v-insight .k {{
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: {C.GOLD};
    margin-bottom: 0.35rem;
}}

.v-insight .body {{
    font-size: 0.89rem;
    color: {C.TEXT_PRIMARY};
    line-height: 1.45;
}}

.v-insight .note {{
    font-size: 0.77rem;
    color: {C.TEXT_MUTED};
    margin-top: 0.3rem;
}}

/* Main Area Streamlit Containers & Inputs */
.stMain [data-testid="stVerticalBlockBorderWrapper"] {{
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER} !important;
    border-radius: 10px !important;
}}

[data-testid="stSelectbox"] > div > div,
[data-testid="stNumberInput"] > div > div > input {{
    background-color: {C.SURFACE_ALT} !important;
    color: {C.TEXT_PRIMARY} !important;
    border-color: {C.BORDER} !important;
}}

[data-testid="stRadio"] > div {{
    gap: 0.55rem;
}}

[data-testid="stRadio"] label[data-baseweb="radio"] {{
    background: {C.SURFACE_ALT};
    border: 1px solid {C.BORDER};
    border-radius: 8px;
    padding: 0.48rem 0.85rem;
    transition: border-color 0.15s ease, background 0.15s ease;
}}

[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {{
    border-color: {C.GOLD};
    background: rgba(212, 175, 55, 0.12);
}}

/* Primary & Secondary Buttons inside Main Area */
.stMain [data-testid="stBaseButton-primary"],
.stMain button[kind="primary"] {{
    background: linear-gradient(135deg, {C.GOLD} 0%, {C.GOLD_LIGHT} 100%) !important;
    color: {C.BG_PRIMARY} !important;
    border: none !important;
    font-weight: 700 !important;
    font-size: 0.96rem !important;
    padding: 0.66rem 1.2rem !important;
    border-radius: 8px !important;
    letter-spacing: 0.01em;
    transition: filter 0.15s ease;
}}

.stMain [data-testid="stBaseButton-primary"] *,
.stMain button[kind="primary"] *,
.stMain [data-testid="stBaseButton-primary"] p,
.stMain button[kind="primary"] p {{
    color: {C.BG_PRIMARY} !important;
    font-weight: 700 !important;
}}

.stMain [data-testid="stBaseButton-primary"]:hover,
.stMain button[kind="primary"]:hover {{
    filter: brightness(1.06);
}}

.stMain [data-testid="stBaseButton-primary"]:disabled,
.stMain button[kind="primary"]:disabled {{
    background: {C.SURFACE_ALT} !important;
    color: {C.TEXT_MUTED} !important;
    border: 1px solid {C.BORDER} !important;
}}

.stMain [data-testid="stBaseButton-secondary"],
.stMain button[kind="secondary"] {{
    background: {C.SURFACE_ALT} !important;
    color: {C.TEXT_PRIMARY} !important;
    border: 1px solid {C.BORDER} !important;
    border-radius: 7px !important;
    font-weight: 500 !important;
}}

.stMain [data-testid="stBaseButton-secondary"]:hover,
.stMain button[kind="secondary"]:hover {{
    border-color: {C.GOLD} !important;
    color: {C.GOLD_LIGHT} !important;
}}

button:focus-visible, a:focus-visible {{
    outline: 2px solid {C.GOLD} !important;
    outline-offset: 2px;
}}

/* Tables & Expanders */
[data-testid="stDataFrame"] {{
    border: 1px solid {C.BORDER};
    border-radius: 8px;
    overflow: hidden;
}}

[data-testid="stExpander"] {{
    background: {C.SURFACE_DARK};
    border: 1px solid {C.BORDER} !important;
    border-radius: 8px !important;
}}

hr {{
    border-color: {C.BORDER};
    margin: 1.4rem 0;
}}

/* Responsive Adjustments */
@media (max-width: 1024px) {{
    .block-container {{
        padding-top: 3.4rem;
        padding-left: 1.35rem;
        padding-right: 1.35rem;
    }}
    .v-hero {{
        padding: 1.5rem 1.4rem;
    }}
}}

@media (max-width: 640px) {{
    .block-container {{
        padding-top: 3.5rem;
        padding-left: 0.9rem;
        padding-right: 0.9rem;
    }}
    .v-brand-bar {{
        padding-bottom: 0.85rem;
    }}
    .v-cmp-pair {{
        grid-template-columns: 1fr;
    }}
}}

@media (prefers-reduced-motion: reduce) {{
    * {{ transition: none !important; animation: none !important; }}
}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
