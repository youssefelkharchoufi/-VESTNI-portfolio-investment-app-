"""Reusable presentation components."""
from __future__ import annotations

import html
from typing import List, Optional, Sequence, Tuple

import streamlit as st

from . import config as C
from . import formatting as F
from . import state
from .theme import stretch


def _e(x) -> str:
    return html.escape(str(x))


def kpi(label: str, value: str, sub: Optional[str] = None, tone: str = "") -> None:
    """tone: '', 'pos', 'neg', 'navy'."""
    sub_html = f'<div class="pf-sub">{_e(sub)}</div>' if sub else ""
    st.markdown(
        f'<div class="pf-card {tone}"><div class="pf-label">{_e(label)}</div>'
        f'<div class="pf-value">{_e(value)}</div>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def kpi_row(items: Sequence[Tuple]) -> None:
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        with col:
            kpi(*item)
    st.write("")


def notice(kind: str, title: str, body: str = "") -> None:
    """kind: warn | error | ok | info."""
    cls = {"warn": "", "error": "error", "ok": "ok", "info": "info"}.get(kind, "")
    body_html = f" {_e(body)}" if body else ""
    st.markdown(f'<div class="pf-notice {cls}"><b>{_e(title)}</b>{body_html}</div>',
                unsafe_allow_html=True)


def identity(title: str, subtitle: str, color: str) -> None:
    st.markdown(
        f'<div class="pf-id"><div class="swatch" style="background:{color}"></div>'
        f'<div><div class="t">{_e(title)}</div><div class="s">{_e(subtitle)}</div></div></div>',
        unsafe_allow_html=True,
    )


def page_link(key: str, label: str, icon: Optional[str] = None) -> None:
    pages = st.session_state.get("pages", {})
    if key in pages:
        st.page_link(pages[key], label=label, icon=icon)


def vega(spec: dict) -> None:
    st.vega_lite_chart(data=None, spec=spec, theme=None, **stretch(st.vega_lite_chart))


def table(rows: List[dict], columns: List[Tuple[str, str]]) -> None:
    """rows: list of dicts; columns: (key, header). Values must already be strings."""
    import pandas as pd

    df = pd.DataFrame([{h: r[k] for k, h in columns} for r in rows])
    st.dataframe(df, hide_index=True, **stretch(st.dataframe))


def config_strip(run: dict) -> None:
    """Configuration that produced the displayed results, plus staleness warning."""
    st.markdown(
        f'<div class="pf-notice info"><b>Configuration used</b> '
        f'{run["horizon"]} trading days · {C.RISK_PROFILES[run["risk"]]["label"].lower()} '
        f'(λ = {run["lam"]:g}) · initial capital {_e(F.money(run["capital"]))} {C.CURRENCY_CODE}</div>',
        unsafe_allow_html=True,
    )
    diffs = state.stale_fields()
    if diffs:
        notice("warn", "These results are out of date.",
               f"You changed the {', '.join(diffs)} after this run. "
               "Run the optimization again on the configuration page to update them.")
        page_link("config", "Go to Investment Configuration", ":material/tune:")


def empty_state() -> None:
    notice("info", "No results yet.",
           "Set your investment preferences and run the optimization to see this page.")
    page_link("config", "Go to Investment Configuration", ":material/tune:")


def run_error(run: dict) -> None:
    err = run["error"]
    notice("error", err.title + ".", err.message)
    with st.expander("Technical details"):
        st.code(f"{err.stage}\n{err.technical}" if err.stage else err.technical)
    page_link("config", "Back to Investment Configuration", ":material/tune:")
