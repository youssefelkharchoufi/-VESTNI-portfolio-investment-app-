"""VESTNI Light & Dark theme engine, motion keyframes, and version-safe helpers."""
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


def build_css(mode: str = C.DEFAULT_THEME, sidebar_pinned: bool = False) -> str:
    t = C.palette(mode)

    desktop_sidebar_css = (
        f"""
        @media (min-width: 769px) and (hover: hover) and (pointer: fine) {{
            section[data-testid="stSidebar"][data-collapsed="false"] {{
                width: 248px !important;
                min-width: 248px !important;
                max-width: 248px !important;
            }}
        }}
        """
        if sidebar_pinned
        else f"""
        @media (min-width: 769px) and (hover: hover) and (pointer: fine) {{
            section[data-testid="stSidebar"][data-collapsed="false"] {{
                width: 74px !important;
                min-width: 74px !important;
                max-width: 74px !important;
                overflow-x: hidden;
                transition:
                    width 240ms cubic-bezier(0.22, 1, 0.36, 1),
                    min-width 240ms cubic-bezier(0.22, 1, 0.36, 1),
                    max-width 240ms cubic-bezier(0.22, 1, 0.36, 1);
            }}
            section[data-testid="stSidebar"][data-collapsed="false"] .v-sb-brand-text,
            section[data-testid="stSidebar"][data-collapsed="false"] .v-sb-section,
            section[data-testid="stSidebar"][data-collapsed="false"] button [data-testid="stMarkdownContainer"],
            section[data-testid="stSidebar"][data-collapsed="false"] button [data-testid="stMarkdownContainer"] p {{
                opacity: 0;
                max-width: 0;
                overflow: hidden;
                white-space: nowrap;
                margin: 0 !important;
                transition: opacity 160ms ease, max-width 220ms cubic-bezier(0.22, 1, 0.36, 1);
            }}
            section[data-testid="stSidebar"][data-collapsed="false"] button {{
                padding-left: 0.72rem !important;
                padding-right: 0.72rem !important;
            }}
            section[data-testid="stSidebar"][data-collapsed="false"]:hover,
            section[data-testid="stSidebar"][data-collapsed="false"]:focus-within {{
                width: 248px !important;
                min-width: 248px !important;
                max-width: 248px !important;
            }}
            section[data-testid="stSidebar"][data-collapsed="false"]:hover .v-sb-brand-text,
            section[data-testid="stSidebar"][data-collapsed="false"]:focus-within .v-sb-brand-text,
            section[data-testid="stSidebar"][data-collapsed="false"]:hover .v-sb-section,
            section[data-testid="stSidebar"][data-collapsed="false"]:focus-within .v-sb-section,
            section[data-testid="stSidebar"][data-collapsed="false"]:hover button [data-testid="stMarkdownContainer"],
            section[data-testid="stSidebar"][data-collapsed="false"]:focus-within button [data-testid="stMarkdownContainer"],
            section[data-testid="stSidebar"][data-collapsed="false"]:hover button [data-testid="stMarkdownContainer"] p,
            section[data-testid="stSidebar"][data-collapsed="false"]:focus-within button [data-testid="stMarkdownContainer"] p {{
                opacity: 1;
                max-width: 190px;
            }}
        }}
        """
    )

    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600;8..60,700&display=swap');

:root {{
    --v-bg: {t["bg"]};
    --v-surface: {t["surface"]};
    --v-surface-alt: {t["surface_alt"]};
    --v-surface-elev: {t["surface_elev"]};
    --v-sidebar-bg: {t["sidebar_bg"]};
    --v-header-bg: {t["header_bg"]};
    --v-gold: {t["gold"]};
    --v-gold-hi: {t["gold_hi"]};
    --v-gold-tint: {t["gold_tint"]};
    --v-gold-border: {t["gold_border"]};
    --v-text: {t["text"]};
    --v-text-2: {t["text_2"]};
    --v-text-muted: {t["text_muted"]};
    --v-border: {t["border"]};
    --v-border-subtle: {t["border_subtle"]};
    --v-pos: {t["positive"]};
    --v-neg: {t["negative"]};
    --v-warn: {t["warning"]};
    --v-info: {t["info"]};
    --v-color-a: {t["color_a"]};
    --v-color-b: {t["color_b"]};
    --v-cta-bg: {t["cta_bg"]};
    --v-cta-text: {t["cta_text"]};
    --v-hero-bg: {t["hero_bg"]};
    --v-summary-bg: {t["summary_bg"]};
    --v-shadow: {t["shadow"]};
    --v-tooltip-bg: {t["tooltip_bg"]};
    --v-grid-line: {t["grid_line"]};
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
    flex-shrink: 0 !important;
}}

.stApp {{
    background: var(--v-bg);
    transition: background-color 220ms ease, color 220ms ease;
}}

/* Clear Streamlit's fixed top header bar */
.block-container {{
    padding-top: 3.35rem;
    padding-bottom: 3.5rem;
    padding-left: 2.2rem;
    padding-right: 2.2rem;
    max-width: 1220px;
}}

header[data-testid="stHeader"] {{
    background: var(--v-header-bg) !important;
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--v-border-subtle);
}}

[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapseButton"] button *,
[data-testid="stExpandSidebarButton"] button,
[data-testid="stExpandSidebarButton"] button * {{
    color: var(--v-text) !important;
    fill: var(--v-text) !important;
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

/* ---- Keyframes ---- */
@keyframes vLogoEnter {{
    0% {{ opacity: 0; transform: scale(0.84) translateY(8px); }}
    100% {{ opacity: 1; transform: scale(1) translateY(0); }}
}}

@keyframes vTextEnter {{
    0% {{ opacity: 0; transform: translateY(8px); letter-spacing: 0.14em; }}
    100% {{ opacity: 1; transform: translateY(0); letter-spacing: 0.1em; }}
}}

@keyframes vSplashOut {{
    0% {{ opacity: 1; visibility: visible; }}
    78% {{ opacity: 1; visibility: visible; }}
    100% {{ opacity: 0; visibility: hidden; pointer-events: none; }}
}}

@keyframes vPageReveal {{
    0% {{ opacity: 0; transform: translateY(10px); }}
    100% {{ opacity: 1; transform: translateY(0); }}
}}

@keyframes vRingPulse {{
    0%, 100% {{ box-shadow: 0 0 0 0 rgba(212, 175, 55, 0.25); }}
    50% {{ box-shadow: 0 0 0 8px rgba(212, 175, 55, 0); }}
}}

/* ---- Branded Opening Splash (once per session, non-blocking) ---- */
.v-splash {{
    position: fixed;
    inset: 0;
    z-index: 999999;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.9rem;
    background: var(--v-bg);
    animation: vSplashOut 1.1s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    pointer-events: all;
}}

.v-splash-logo {{
    width: 72px;
    height: 72px;
    border-radius: 18px;
    border: 1px solid var(--v-gold-border);
    box-shadow: 0 12px 36px rgba(0, 0, 0, 0.28);
    animation: vLogoEnter 480ms cubic-bezier(0.22, 1, 0.36, 1) both;
}}

.v-splash-wordmark {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.85rem;
    font-weight: 700;
    color: var(--v-text);
    animation: vTextEnter 460ms 140ms cubic-bezier(0.22, 1, 0.36, 1) both;
}}

.v-splash-tag {{
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--v-gold);
    animation: vTextEnter 460ms 220ms cubic-bezier(0.22, 1, 0.36, 1) both;
}}

/* ---- Staggered Page Reveal ---- */
.v-reveal {{
    animation: vPageReveal 380ms cubic-bezier(0.22, 1, 0.36, 1) both;
}}
.v-delay-1 {{ animation-delay: 50ms; }}
.v-delay-2 {{ animation-delay: 110ms; }}
.v-delay-3 {{ animation-delay: 170ms; }}

/* ---- Persistent Sidebar ---- */
section[data-testid="stSidebar"] {{
    background: var(--v-sidebar-bg) !important;
    border-right: 1px solid var(--v-border);
}}

section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
    padding-top: 1rem;
    padding-left: 0.8rem;
    padding-right: 0.8rem;
}}

.v-sb-brand {{
    display: flex;
    align-items: center;
    gap: 0.72rem;
    padding: 0.3rem 0.1rem 0.9rem 0.1rem;
    margin-bottom: 0.85rem;
    border-bottom: 1px solid var(--v-border);
    min-height: 52px;
}}

.v-sb-logo {{
    width: 36px;
    height: 36px;
    border-radius: 9px;
    display: block;
    flex-shrink: 0;
    border: 1px solid var(--v-gold-border);
}}

.v-sb-name {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.14rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--v-text);
    line-height: 1.1;
}}

.v-sb-tag {{
    font-size: 0.61rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--v-gold);
    margin-top: 0.16rem;
    white-space: nowrap;
}}

.v-sb-section {{
    font-size: 0.66rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--v-text-muted);
    padding: 0 0.25rem 0.48rem 0.25rem;
}}

/* Sidebar navigation buttons */
section[data-testid="stSidebar"] button {{
    justify-content: flex-start !important;
    text-align: left !important;
    gap: 0.55rem !important;
    padding: 0.58rem 0.78rem !important;
    border-radius: 8px !important;
    font-size: 0.88rem !important;
    margin-bottom: 0.22rem !important;
    min-height: 40px !important;
    transition:
        background-color 170ms ease,
        border-color 170ms ease,
        color 170ms ease,
        transform 150ms cubic-bezier(0.22, 1, 0.36, 1) !important;
}}

section[data-testid="stSidebar"] button > div {{
    display: flex;
    align-items: center;
    gap: 0.58rem;
}}

section[data-testid="stSidebar"] button:hover:not(:disabled) {{
    transform: translateX(2px);
}}

section[data-testid="stSidebar"] button:active:not(:disabled) {{
    transform: scale(0.985);
}}

/* Active sidebar page */
section[data-testid="stSidebar"] button[kind="primary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {{
    background: var(--v-gold-tint) !important;
    color: var(--v-gold-hi) !important;
    border: 1px solid var(--v-gold-border) !important;
    box-shadow: inset 3px 0 0 var(--v-gold) !important;
    font-weight: 600 !important;
}}

section[data-testid="stSidebar"] button[kind="primary"] p,
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] p,
section[data-testid="stSidebar"] button[kind="primary"] span,
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] span {{
    color: var(--v-gold-hi) !important;
}}

/* Inactive available sidebar page */
section[data-testid="stSidebar"] button[kind="secondary"],
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {{
    background: transparent !important;
    color: var(--v-text-2) !important;
    border: 1px solid transparent !important;
    font-weight: 500 !important;
}}

section[data-testid="stSidebar"] button[kind="secondary"] p,
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] p {{
    color: var(--v-text-2) !important;
}}

section[data-testid="stSidebar"] button[kind="secondary"]:hover:not(:disabled),
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
    background: var(--v-surface) !important;
    color: var(--v-text) !important;
    border-color: var(--v-border) !important;
}}

section[data-testid="stSidebar"] button[kind="secondary"]:hover:not(:disabled) p,
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover:not(:disabled) p {{
    color: var(--v-text) !important;
}}

/* Unavailable sidebar page */
section[data-testid="stSidebar"] button:disabled,
section[data-testid="stSidebar"] button:disabled p,
section[data-testid="stSidebar"] button:disabled span {{
    background: transparent !important;
    color: var(--v-text-muted) !important;
    opacity: 0.48;
    border-color: transparent !important;
    cursor: not-allowed !important;
}}

section[data-testid="stSidebar"] .v-sb-pin-wrap {{
    margin-top: 0.6rem;
    padding-top: 0.65rem;
    border-top: 1px solid var(--v-border-subtle);
}}

{desktop_sidebar_css}

/* ---- Typography ---- */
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

/* ---- Header Brand Bar ---- */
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
    border: 1px solid var(--v-gold-border);
    box-shadow: var(--v-shadow);
}}

.v-brand-text {{ min-width: 0; }}

.v-brand-name {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.38rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--v-text);
    line-height: 1.12;
}}

.v-brand-tag {{
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--v-gold);
    margin-top: 0.16rem;
}}

.v-header-right {{
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 0.6rem;
    flex-wrap: wrap;
}}

.v-status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.48rem;
    padding: 0.36rem 0.78rem;
    border-radius: 999px;
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    color: var(--v-text-2);
    font-size: 0.78rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums lining-nums;
    white-space: nowrap;
}}

.v-status-pill.active {{
    border-color: var(--v-gold-border);
    color: var(--v-gold-hi);
}}

.v-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--v-text-muted);
    flex-shrink: 0;
}}

.v-status-pill.active .v-dot {{
    background: var(--v-gold);
}}

.v-header-divider {{
    height: 1px;
    background: var(--v-border);
    margin: 0.65rem 0 1.25rem 0;
}}

/* ---- Hero ---- */
.v-hero {{
    background: var(--v-hero-bg);
    border: 1px solid var(--v-border);
    border-left: 3px solid var(--v-gold);
    border-radius: 12px;
    padding: 1.9rem 2.15rem;
    margin-bottom: 1.45rem;
    box-shadow: var(--v-shadow);
}}

.v-eyebrow {{
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--v-gold);
    margin-bottom: 0.5rem;
}}

.v-hero h1 {{
    color: var(--v-text);
    margin: 0 0 0.6rem 0;
    font-size: clamp(1.8rem, 3vw, 2.4rem);
}}

.v-hero p {{
    color: var(--v-text-2);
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
    padding: 0.32rem 0.72rem;
    border-radius: 6px;
    background: var(--v-surface-alt);
    border: 1px solid var(--v-border);
    color: var(--v-text-2);
    font-size: 0.79rem;
    font-weight: 500;
}}

/* ---- Section Headers ---- */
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
    color: var(--v-text);
    line-height: 1.15;
}}

.v-id-sub {{
    color: var(--v-text-2);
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
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    color: var(--v-text-2);
}}

.v-badge.ok {{
    border-color: var(--v-pos);
    color: var(--v-pos);
    background: rgba(52, 199, 123, 0.08);
}}

.v-badge.warn {{
    border-color: var(--v-warn);
    color: var(--v-warn);
    background: rgba(232, 184, 75, 0.08);
}}

.v-badge.err {{
    border-color: var(--v-neg);
    color: var(--v-neg);
    background: rgba(224, 108, 117, 0.08);
}}

/* ---- Context Bar ---- */
.v-context-bar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem 1.35rem;
    padding: 0.68rem 1rem;
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-radius: 8px;
    margin-bottom: 1.2rem;
    font-size: 0.85rem;
    color: var(--v-text-2);
    font-variant-numeric: tabular-nums lining-nums;
}}

.v-context-bar strong {{ color: var(--v-text); font-weight: 600; }}
.v-context-tag {{
    color: var(--v-gold);
    font-weight: 600;
    text-transform: uppercase;
    font-size: 0.72rem;
    letter-spacing: 0.1em;
}}

/* ---- KPI Cards ---- */
.v-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(205px, 1fr));
    gap: 0.85rem;
    margin-bottom: 0.25rem;
}}

.v-kpi {{
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-radius: 10px;
    padding: 1rem 1.15rem;
    height: 100%;
    min-width: 0;
    box-shadow: var(--v-shadow);
    transition: border-color 180ms ease, transform 180ms cubic-bezier(0.22, 1, 0.36, 1);
}}

.v-kpi:hover {{
    border-color: var(--v-gold-border);
    transform: translateY(-2px);
}}

.v-kpi.accent-gold {{ border-top: 2px solid var(--v-color-b); }}
.v-kpi.accent-blue {{ border-top: 2px solid var(--v-color-a); }}
.v-kpi.accent-pos {{ border-top: 2px solid var(--v-pos); }}
.v-kpi.accent-neg {{ border-top: 2px solid var(--v-neg); }}

.v-kpi-label {{
    color: var(--v-text-2);
    font-size: 0.79rem;
    font-weight: 500;
    letter-spacing: 0.02em;
    margin-bottom: 0.35rem;
}}

.v-kpi-value {{
    font-size: clamp(1.25rem, 2vw, 1.65rem);
    font-weight: 600;
    color: var(--v-text);
    font-variant-numeric: tabular-nums lining-nums;
    line-height: 1.2;
}}

.v-kpi.pos .v-kpi-value {{ color: var(--v-pos); }}
.v-kpi.neg .v-kpi-value {{ color: var(--v-neg); }}
.v-kpi.gold .v-kpi-value {{ color: var(--v-gold); }}

.v-kpi-sub {{
    color: var(--v-text-muted);
    font-size: 0.77rem;
    margin-top: 0.3rem;
    line-height: 1.35;
}}

/* ---- Secondary Strip ---- */
.v-substrip {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
    gap: 0.75rem;
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-radius: 8px;
    padding: 0.85rem 1.1rem;
    margin: 0.85rem 0 1.35rem 0;
}}

.v-submetric .lbl {{ font-size: 0.74rem; color: var(--v-text-muted); margin-bottom: 0.15rem; }}
.v-submetric .val {{
    font-size: 0.94rem;
    font-weight: 600;
    color: var(--v-text);
    font-variant-numeric: tabular-nums lining-nums;
}}

/* ---- Summary Card on Home ---- */
.v-summary-panel {{
    background: var(--v-summary-bg);
    border: 1px solid var(--v-border);
    border-top: 2px solid var(--v-gold);
    border-radius: 10px;
    padding: 1.3rem 1.35rem;
    margin-bottom: 0.9rem;
    box-shadow: var(--v-shadow);
}}

.v-summary-title {{
    font-family: 'Source Serif 4', Georgia, serif;
    font-size: 1.12rem;
    font-weight: 600;
    color: var(--v-text);
    margin-bottom: 0.85rem;
}}

.v-summary-row {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.75rem;
    padding: 0.56rem 0;
    border-bottom: 1px solid var(--v-border-subtle);
    font-size: 0.89rem;
}}

.v-summary-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
.v-summary-row .k {{ color: var(--v-text-2); }}
.v-summary-row .v {{
    color: var(--v-text);
    font-weight: 600;
    text-align: right;
    font-variant-numeric: tabular-nums lining-nums;
}}
.v-summary-row .v.gold {{ color: var(--v-gold); }}

/* ---- Comparison Cards ---- */
.v-cmp-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
    gap: 0.85rem;
    margin-bottom: 1.15rem;
}}

.v-cmp-card {{
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-radius: 10px;
    padding: 0.95rem 1.05rem;
    height: 100%;
    min-width: 0;
    overflow: hidden;
    box-shadow: var(--v-shadow);
    transition: border-color 180ms ease, transform 180ms cubic-bezier(0.22, 1, 0.36, 1);
}}

.v-cmp-card:hover {{
    border-color: var(--v-gold-border);
    transform: translateY(-2px);
}}

.v-cmp-title {{
    font-size: 0.79rem;
    font-weight: 500;
    color: var(--v-text-2);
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
    background: var(--v-surface-alt);
    border: 1px solid var(--v-border-subtle);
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

.v-cmp-side .tag.a {{ color: var(--v-color-a); }}
.v-cmp-side .tag.b {{ color: var(--v-color-b); }}

.v-cmp-side .num {{
    font-size: 1.06rem;
    font-weight: 600;
    color: var(--v-text);
    font-variant-numeric: tabular-nums lining-nums;
}}

.v-cmp-delta {{
    margin-top: 0.52rem;
    font-size: 0.77rem;
    color: var(--v-text-muted);
    font-variant-numeric: tabular-nums lining-nums;
}}

/* ---- Notices & Insight Cards ---- */
.v-notice {{
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-left: 3px solid var(--v-gold);
    border-radius: 8px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0 0.85rem 0;
    font-size: 0.89rem;
    color: var(--v-text-2);
    line-height: 1.5;
}}

.v-notice strong {{ color: var(--v-text); font-weight: 600; }}
.v-notice.error {{ border-left-color: var(--v-neg); }}
.v-notice.ok {{ border-left-color: var(--v-pos); }}
.v-notice.info {{ border-left-color: var(--v-info); }}
.v-notice.warn {{ border-left-color: var(--v-warn); }}

.v-insight-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.85rem;
    margin: 0.75rem 0 1.25rem 0;
}}

.v-insight {{
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-radius: 9px;
    padding: 0.95rem 1.05rem;
    box-shadow: var(--v-shadow);
}}

.v-insight .k {{
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--v-gold);
    margin-bottom: 0.35rem;
}}

.v-insight .body {{ font-size: 0.89rem; color: var(--v-text); line-height: 1.45; }}
.v-insight .note {{ font-size: 0.77rem; color: var(--v-text-muted); margin-top: 0.3rem; }}

/* ---- Bespoke Theme-Consistent Financial Tables ---- */
.v-table-wrap {{
    width: 100%;
    overflow-x: auto;
    background: var(--v-surface);
    border: 1px solid var(--v-border);
    border-radius: 10px;
    box-shadow: var(--v-shadow);
    margin-bottom: 0.6rem;
}}

table.v-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88rem;
    font-variant-numeric: tabular-nums lining-nums;
}}

table.v-table thead th {{
    background: var(--v-surface-alt);
    color: var(--v-text-2);
    font-weight: 600;
    font-size: 0.76rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 0.72rem 0.95rem;
    border-bottom: 1px solid var(--v-border);
    text-align: left;
    white-space: nowrap;
}}

table.v-table thead th.num,
table.v-table tbody td.num {{
    text-align: right;
}}

table.v-table tbody td {{
    padding: 0.68rem 0.95rem;
    border-bottom: 1px solid var(--v-border-subtle);
    color: var(--v-text);
    vertical-align: middle;
}}

table.v-table tbody tr:last-child td {{
    border-bottom: none;
}}

table.v-table tbody tr {{
    transition: background-color 140ms ease;
}}

table.v-table tbody tr:hover {{
    background: var(--v-surface-elev);
}}

/* ---- Streamlit Native Widgets & Dropdown Popovers (Full Light/Dark Sync) ---- */
.stMain [data-testid="stVerticalBlockBorderWrapper"] {{
    background: var(--v-surface);
    border: 1px solid var(--v-border) !important;
    border-radius: 10px !important;
    box-shadow: var(--v-shadow);
    transition: border-color 180ms ease;
}}

.stMain [data-testid="stVerticalBlockBorderWrapper"]:hover {{
    border-color: var(--v-gold-border) !important;
}}

[data-testid="stSelectbox"] > div > div,
[data-testid="stSelectbox"] .react-aria-ComboBox > div,
[data-testid="stSelectbox"] input,
[data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stNumberInput"] > div > div,
[data-testid="stNumberInput"] input {{
    background-color: var(--v-surface-alt) !important;
    color: var(--v-text) !important;
    -webkit-text-fill-color: var(--v-text) !important;
    border-color: var(--v-border) !important;
}}

[data-testid="stSelectbox"] .react-aria-ComboBox *,
[data-testid="stSelectbox"] [data-baseweb="select"] *,
[data-testid="stSelectbox"] label p,
[data-testid="stNumberInput"] label p {{
    color: var(--v-text) !important;
}}

[data-testid="stSelectbox"] svg,
[data-testid="stNumberInput"] svg {{
    fill: var(--v-text-2) !important;
    color: var(--v-text-2) !important;
}}

.react-aria-Popover,
.react-aria-ListBox,
div[data-baseweb="popover"],
div[data-baseweb="popover"] > div,
ul[role="listbox"],
[role="listbox"] {{
    background-color: var(--v-surface) !important;
    color: var(--v-text) !important;
    border: 1px solid var(--v-border) !important;
}}

.react-aria-ListBoxItem,
li[role="option"],
[role="option"] {{
    background-color: var(--v-surface) !important;
    color: var(--v-text) !important;
}}

.react-aria-ListBoxItem:hover,
.react-aria-ListBoxItem[data-focused="true"],
.react-aria-ListBoxItem[data-selected="true"],
li[role="option"]:hover,
li[role="option"][aria-selected="true"],
[role="option"]:hover,
[role="option"][aria-selected="true"] {{
    background-color: var(--v-surface-alt) !important;
    color: var(--v-gold) !important;
}}

[data-testid="stRadio"] > div {{ gap: 0.55rem; }}

[data-testid="stRadio"] label[data-baseweb="radio"] {{
    background: var(--v-surface-alt);
    border: 1px solid var(--v-border);
    border-radius: 8px;
    padding: 0.48rem 0.85rem;
    transition: border-color 160ms ease, background-color 160ms ease, transform 140ms ease;
}}

[data-testid="stRadio"] label[data-baseweb="radio"]:hover {{
    border-color: var(--v-gold-border);
}}

[data-testid="stRadio"] label[data-baseweb="radio"] p {{
    color: var(--v-text) !important;
}}

[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {{
    border-color: var(--v-gold);
    background: var(--v-gold-tint);
}}

/* Main Area Buttons & Micro-Interactions */
.stMain [data-testid="stBaseButton-primary"],
.stMain button[kind="primary"] {{
    background: var(--v-cta-bg) !important;
    color: var(--v-cta-text) !important;
    border: none !important;
    font-weight: 700 !important;
    font-size: 0.96rem !important;
    padding: 0.68rem 1.25rem !important;
    border-radius: 8px !important;
    letter-spacing: 0.01em;
    box-shadow: 0 4px 14px rgba(212, 175, 55, 0.22);
    transition: filter 170ms ease, transform 150ms cubic-bezier(0.22, 1, 0.36, 1), box-shadow 170ms ease !important;
}}

.stMain [data-testid="stBaseButton-primary"] *,
.stMain button[kind="primary"] *,
.stMain [data-testid="stBaseButton-primary"] p,
.stMain button[kind="primary"] p {{
    color: var(--v-cta-text) !important;
    font-weight: 700 !important;
}}

.stMain [data-testid="stBaseButton-primary"]:hover:not(:disabled),
.stMain button[kind="primary"]:hover:not(:disabled) {{
    filter: brightness(1.05);
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(212, 175, 55, 0.32);
}}

.stMain [data-testid="stBaseButton-primary"]:active:not(:disabled),
.stMain button[kind="primary"]:active:not(:disabled) {{
    transform: scale(0.985);
}}

.stMain [data-testid="stBaseButton-primary"]:disabled,
.stMain button[kind="primary"]:disabled {{
    background: var(--v-surface-alt) !important;
    color: var(--v-text-muted) !important;
    border: 1px solid var(--v-border) !important;
    box-shadow: none !important;
}}

.stMain [data-testid="stBaseButton-primary"]:disabled *,
.stMain button[kind="primary"]:disabled * {{
    color: var(--v-text-muted) !important;
}}

.stMain [data-testid="stBaseButton-secondary"],
.stMain button[kind="secondary"] {{
    background: var(--v-surface-alt) !important;
    color: var(--v-text) !important;
    border: 1px solid var(--v-border) !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: border-color 160ms ease, background-color 160ms ease, color 160ms ease, transform 140ms ease !important;
}}

.stMain [data-testid="stBaseButton-secondary"] p,
.stMain button[kind="secondary"] p {{
    color: var(--v-text) !important;
}}

.stMain [data-testid="stBaseButton-secondary"]:hover:not(:disabled),
.stMain button[kind="secondary"]:hover:not(:disabled) {{
    border-color: var(--v-gold) !important;
    background: var(--v-surface-elev) !important;
    transform: translateY(-1px);
}}

.stMain [data-testid="stBaseButton-secondary"]:active:not(:disabled),
.stMain button[kind="secondary"]:active:not(:disabled) {{
    transform: scale(0.985);
}}

button:focus-visible, a:focus-visible {{
    outline: 2px solid var(--v-gold) !important;
    outline-offset: 2px;
}}

/* Expanders, Status, Captions */
[data-testid="stExpander"] {{
    background: var(--v-surface) !important;
    border: 1px solid var(--v-border) !important;
    border-radius: 8px !important;
}}

[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {{
    color: var(--v-text) !important;
}}

[data-testid="stStatus"] {{
    background: var(--v-surface) !important;
    border: 1px solid var(--v-gold-border) !important;
    border-radius: 10px !important;
}}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {{
    color: var(--v-text-muted) !important;
}}

hr {{ border-color: var(--v-border); margin: 1.4rem 0; }}

/* ---- Responsive ---- */
@media (max-width: 1024px) {{
    .block-container {{
        padding-top: 3.35rem;
        padding-left: 1.35rem;
        padding-right: 1.35rem;
    }}
    .v-hero {{ padding: 1.5rem 1.4rem; }}
}}

@media (max-width: 768px), (hover: none) {{
    section[data-testid="stSidebar"] {{
        width: 248px !important;
        min-width: 248px !important;
        max-width: 248px !important;
    }}
}}

@media (max-width: 640px) {{
    .block-container {{
        padding-top: 3.45rem;
        padding-left: 0.9rem;
        padding-right: 0.9rem;
    }}
    .v-cmp-pair {{ grid-template-columns: 1fr; }}
}}

/* ---- Reduced Motion Accessibility ---- */
@media (prefers-reduced-motion: reduce) {{
    .v-splash {{ display: none !important; }}
    .v-reveal, .v-delay-1, .v-delay-2, .v-delay-3 {{ animation: none !important; }}
    *, *::before, *::after {{
        transition-duration: 0.01ms !important;
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
    }}
}}
</style>
"""


def inject(mode: str = C.DEFAULT_THEME, sidebar_pinned: bool = False) -> None:
    st.markdown(build_css(mode=mode, sidebar_pinned=sidebar_pinned), unsafe_allow_html=True)
