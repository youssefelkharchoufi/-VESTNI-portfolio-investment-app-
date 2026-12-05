"""Reusable VESTNI presentation components."""
from __future__ import annotations

import html
from typing import List, Optional, Sequence, Tuple

import streamlit as st

from . import config as C
from . import formatting as F
from . import state
from .theme import logo_data_uri, stretch


def _e(x) -> str:
    return html.escape(str(x))


def brand_header(status_text: Optional[str] = None, active: bool = False) -> None:
    """Top VESTNI brand bar with official logo, wordmark, tagline, and status pill."""
    pill_cls = "v-status-pill active" if active else "v-status-pill"
    pill_html = (
        f'<div class="{pill_cls}"><span class="v-dot"></span><span>{_e(status_text)}</span></div>'
        if status_text
        else ""
    )
    st.markdown(
        f"""
        <div class="v-brand-bar">
            <div class="v-brand-left">
                <img class="v-brand-logo" src="{logo_data_uri()}" alt="VESTNI logo" />
                <div class="v-brand-text">
                    <div class="v-brand-name">VESTNI</div>
                    <div class="v-brand-tag">Portfolio Intelligence</div>
                </div>
            </div>
            {pill_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _kpi_html(
    label: str,
    value: str,
    sub: Optional[str] = None,
    tone: str = "",
    accent: str = "",
) -> str:
    sub_html = f'<div class="v-kpi-sub">{_e(sub)}</div>' if sub else ""
    cls = " ".join(p for p in ("v-kpi", tone, accent) if p)
    return (
        f'<div class="{cls}"><div class="v-kpi-label">{_e(label)}</div>'
        f'<div class="v-kpi-value">{_e(value)}</div>{sub_html}</div>'
    )


def kpi(
    label: str,
    value: str,
    sub: Optional[str] = None,
    tone: str = "",
    accent: str = "",
) -> None:
    """Render one KPI card.

    tone: '', 'pos', 'neg', 'gold'
    accent: '', 'accent-gold', 'accent-blue', 'accent-pos', 'accent-neg'
    """
    st.markdown(_kpi_html(label, value, sub, tone, accent), unsafe_allow_html=True)


def kpi_row(items: Sequence[Tuple]) -> None:
    cards = "".join(_kpi_html(*item) for item in items)
    st.markdown(f'<div class="v-kpi-grid">{cards}</div>', unsafe_allow_html=True)


def substrip(items: Sequence[Tuple[str, str]]) -> None:
    cells = "".join(
        f'<div class="v-submetric"><div class="lbl">{_e(lbl)}</div>'
        f'<div class="val">{_e(val)}</div></div>'
        for lbl, val in items
    )
    st.markdown(f'<div class="v-substrip">{cells}</div>', unsafe_allow_html=True)


def notice(kind: str, title: str, body: str = "") -> None:
    """kind: warn | error | ok | info | gold."""
    cls = {"warn": "warn", "error": "error", "ok": "ok", "info": "info", "gold": ""}.get(kind, "")
    body_html = f" {_e(body)}" if body else ""
    st.markdown(
        f'<div class="v-notice {cls}"><strong>{_e(title)}</strong>{body_html}</div>',
        unsafe_allow_html=True,
    )


def portfolio_header(
    title: str,
    subtitle: str,
    accent_color: str,
    badge_text: str,
    badge_tone: str = "ok",
) -> None:
    st.markdown(
        f"""
        <div class="v-page-head">
            <div class="v-id">
                <div class="v-id-bar" style="background:{accent_color}"></div>
                <div>
                    <div class="v-id-title">{_e(title)}</div>
                    <div class="v-id-sub">{_e(subtitle)}</div>
                </div>
            </div>
            <div class="v-badge {badge_tone}">{_e(badge_text)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_link(key: str, label: str, icon: Optional[str] = None) -> None:
    pages = st.session_state.get("pages", {})
    if key in pages:
        st.page_link(pages[key], label=label, icon=icon)


def vega(spec: dict) -> None:
    st.vega_lite_chart(data=None, spec=spec, theme=None, **stretch(st.vega_lite_chart))


def table(rows: List[dict], columns: List[Tuple[str, str]], height: Optional[int] = None) -> None:
    """rows: list of dicts; columns: (key, header). Values must already be strings."""
    import pandas as pd

    df = pd.DataFrame([{h: r[k] for k, h in columns} for r in rows])
    kwargs = stretch(st.dataframe)
    if height is not None:
        kwargs["height"] = height
    st.dataframe(df, hide_index=True, **kwargs)


def config_strip(run: dict) -> None:
    """Configuration that produced the displayed results, plus staleness notice."""
    risk_label = C.RISK_PROFILES[run["risk"]]["title"]
    st.markdown(
        f"""
        <div class="v-context-bar">
            <span class="v-context-tag">Active Profile</span>
            <span>Horizon: <strong>{run["horizon"]} trading days</strong></span>
            <span>Risk: <strong>{_e(risk_label)} (λ = {run["lam"]:g})</strong></span>
            <span>Capital: <strong>{_e(F.money(run["capital"]))} {C.CURRENCY_CODE}</strong></span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    diffs = state.stale_fields()
    if diffs:
        notice(
            "warn",
            "Configuration changed since this run.",
            f"You updated the {', '.join(diffs)} on Home. Generate again on Home to refresh these portfolios.",
        )


def empty_state() -> None:
    notice(
        "info",
        "No portfolios generated yet.",
        "Configure your horizon, risk tolerance, and capital on Home to generate your portfolios.",
    )
    page_link("home", "Go to Home & Configuration", ":material/home:")


def run_error(run: dict) -> None:
    err = run["error"]
    notice("error", err.title + ".", err.message)
    with st.expander("Developer diagnostics"):
        st.code(f"{err.stage}\n{err.technical}" if err.stage else err.technical)
    page_link("home", "Return to Home", ":material/home:")
