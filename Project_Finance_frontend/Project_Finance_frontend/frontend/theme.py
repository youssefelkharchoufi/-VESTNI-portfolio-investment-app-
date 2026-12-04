"""Royal Navy & Gold styling: one stylesheet plus version-safe Streamlit helpers."""
from __future__ import annotations

import inspect

import streamlit as st

from . import config as C


def _version() -> tuple:
    parts = []
    for p in st.__version__.split(".")[:2]:
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def stretch(fn) -> dict:
    """Keyword arguments making an element fill its container, on any Streamlit
    version (use_container_width was replaced by width="stretch")."""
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
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap');

html, body, [class*="st-"], .stApp {{ font-family: 'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif; }}
.stApp {{ background: {C.IVORY}; color: {C.TEXT}; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1180px; }}

h1, h2, h3 {{ font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif; color: {C.NAVY}; letter-spacing: -0.01em; }}
h1 {{ font-weight: 600; font-size: 2.1rem; }}
h2 {{ font-weight: 600; font-size: 1.5rem; margin-top: 1.6rem; }}
h3 {{ font-weight: 600; font-size: 1.15rem; }}
.pf-num {{ font-variant-numeric: tabular-nums lining-nums; }}
p, li {{ line-height: 1.6; }}
.pf-lead {{ color: {C.TEXT_2}; font-size: 1.05rem; max-width: 68ch; }}

/* Sidebar */
[data-testid="stSidebar"] {{ background: {C.NAVY}; border-right: 1px solid {C.NAVY_2}; }}
[data-testid="stSidebar"] * {{ color: {C.IVORY}; }}
[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {{ border-radius: 6px; }}
[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background: {C.NAVY_CARD}; box-shadow: inset 3px 0 0 {C.GOLD}; }}
.pf-brand {{ font-family: 'Source Serif 4', Georgia, serif; font-size: 1.35rem; color: {C.IVORY};
    padding: .2rem 0 .8rem 0; border-bottom: 1px solid {C.GOLD}; margin-bottom: .6rem; }}
.pf-brand small {{ display:block; font-family:'IBM Plex Sans',sans-serif; font-size:.78rem; color:#AEB6C2; margin-top:.15rem; }}

/* Hero */
.pf-hero {{ background: {C.NAVY}; color: {C.IVORY}; padding: 2.4rem 2.6rem; border-radius: 4px;
    border-bottom: 3px solid {C.GOLD}; margin-bottom: 1.6rem; }}
.pf-hero h1 {{ color: {C.IVORY}; font-size: 2.3rem; line-height: 1.2; margin: 0 0 .8rem 0; max-width: 24ch; }}
.pf-hero p {{ color: #C9CFD8; max-width: 62ch; margin: 0; font-size: 1.02rem; }}

/* Cards */
.pf-card {{ background: {C.WHITE}; border: 1px solid {C.BORDER}; border-radius: 4px; padding: 1rem 1.15rem; height: 100%; }}
.pf-card .pf-label {{ color: {C.TEXT_2}; font-size: .82rem; margin-bottom: .25rem; }}
.pf-card .pf-value {{ font-family: 'IBM Plex Sans', sans-serif; font-weight: 600; font-size: 1.55rem; color: {C.NAVY};
    font-variant-numeric: tabular-nums lining-nums; line-height: 1.2; }}
.pf-card .pf-sub {{ color: {C.TEXT_2}; font-size: .8rem; margin-top: .2rem; }}
.pf-card.pos .pf-value {{ color: {C.POSITIVE}; }}
.pf-card.neg .pf-value {{ color: {C.NEGATIVE}; }}
.pf-card.navy {{ background: {C.NAVY_CARD}; border-color: {C.NAVY_CARD}; }}
.pf-card.navy .pf-label, .pf-card.navy .pf-sub {{ color: #AEB6C2; }}
.pf-card.navy .pf-value {{ color: {C.IVORY}; }}

/* Portfolio identity bars */
.pf-id {{ display:flex; align-items:center; gap:.7rem; margin-bottom:.4rem; }}
.pf-id .swatch {{ width:6px; height:2.4rem; border-radius:2px; }}
.pf-id .t {{ font-family:'Source Serif 4',Georgia,serif; font-size:1.7rem; font-weight:600; color:{C.NAVY}; line-height:1.15; }}
.pf-id .s {{ color:{C.TEXT_2}; font-size:.9rem; }}

/* Notices */
.pf-notice {{ border:1px solid {C.BORDER}; border-left:4px solid {C.GOLD}; background:{C.WHITE};
    padding:.75rem 1rem; border-radius:3px; margin:.5rem 0 .9rem 0; }}
.pf-notice b {{ color:{C.NAVY}; }}
.pf-notice.error {{ border-left-color:{C.NEGATIVE}; }}
.pf-notice.ok {{ border-left-color:{C.POSITIVE}; }}
.pf-notice.info {{ border-left-color:{C.NAVY}; }}

/* Workflow steps (a true sequence, so numbered) */
.pf-step {{ display:flex; gap:.9rem; padding:.7rem 0; border-bottom:1px solid {C.BORDER}; }}
.pf-step:last-child {{ border-bottom:none; }}
.pf-step .n {{ flex:0 0 1.9rem; height:1.9rem; border-radius:50%; background:{C.NAVY}; color:{C.GOLD_HI};
    display:flex; align-items:center; justify-content:center; font-weight:600; font-size:.9rem; }}
.pf-step .b b {{ color:{C.NAVY}; }}
.pf-step .b span {{ color:{C.TEXT_2}; display:block; font-size:.92rem; }}

/* Buttons */
[data-testid="stBaseButton-primary"], button[kind="primary"] {{
    background:{C.GOLD}; color:{C.NAVY}; border:1px solid {C.GOLD}; font-weight:600; border-radius:3px; }}
[data-testid="stBaseButton-primary"]:hover, button[kind="primary"]:hover {{
    background:{C.GOLD_HI}; border-color:{C.GOLD_HI}; color:{C.NAVY}; }}
[data-testid="stBaseButton-primary"]:disabled, button[kind="primary"]:disabled {{ background:{C.BORDER}; color:{C.TEXT_2}; border-color:{C.BORDER}; }}
[data-testid="stBaseButton-secondary"] {{ border-radius:3px; border-color:{C.NAVY}; color:{C.NAVY}; }}
button:focus-visible, a:focus-visible {{ outline: 2px solid {C.GOLD}; outline-offset: 2px; }}

/* Native containers with border act as analytical panels */
[data-testid="stVerticalBlockBorderWrapper"] {{ background:{C.WHITE}; border-color:{C.BORDER}; border-radius:4px; }}
[data-testid="stDataFrame"] {{ border:1px solid {C.BORDER}; border-radius:3px; }}
[data-testid="stExpander"] {{ background:{C.WHITE}; border-color:{C.BORDER}; }}
hr {{ border-color:{C.BORDER}; }}
footer, [data-testid="stToolbar"] {{ visibility: hidden; height: 0; }}

@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
