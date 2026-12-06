"""Reusable VESTNI presentation components (Light/Dark & motion-aware)."""
from __future__ import annotations

import html
import json
import uuid
from typing import Iterable, List, Optional, Sequence, Tuple

import streamlit as st

from . import config as C
from . import formatting as F
from . import state
from .theme import logo_data_uri, stretch


def _e(x) -> str:
    return html.escape(str(x))


def render_intro_splash() -> None:
    """Render the branded VESTNI opening animation once per browser session."""
    if st.session_state.get("intro_shown", False):
        return
    st.session_state["intro_shown"] = True
    st.markdown(
        f"""
        <div class="v-splash" aria-hidden="true">
            <img class="v-splash-logo" src="{logo_data_uri()}" alt="" />
            <div class="v-splash-wordmark">VESTNI</div>
            <div class="v-splash-tag">Portfolio Intelligence</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def brand_header(status_text: Optional[str] = None, active: bool = False) -> None:
    """Top VESTNI brand header with official logo, status pill, and Light/Dark toggle."""
    mode = state.theme_mode()
    pill_cls = "v-status-pill active" if active else "v-status-pill"
    pill_html = (
        f'<div class="{pill_cls}"><span class="v-dot"></span><span>{_e(status_text)}</span></div>'
        if status_text
        else ""
    )

    left, mid, right = st.columns([1.65, 1.05, 0.72], vertical_alignment="center")
    with left:
        st.markdown(
            f"""
            <div class="v-brand-left">
                <img class="v-brand-logo" src="{logo_data_uri()}" alt="VESTNI logo" />
                <div class="v-brand-text">
                    <div class="v-brand-name">VESTNI</div>
                    <div class="v-brand-tag">Portfolio Intelligence</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with mid:
        if pill_html:
            st.markdown(f'<div class="v-header-right">{pill_html}</div>', unsafe_allow_html=True)
    with right:
        toggle_label = "Light" if mode == "dark" else "Dark"
        toggle_icon = ":material/light_mode:" if mode == "dark" else ":material/dark_mode:"
        st.button(
            toggle_label,
            key="v_theme_toggle",
            icon=toggle_icon,
            type="secondary",
            help=f"Switch to {toggle_label.lower()} mode",
            on_click=state.toggle_theme,
            **stretch(st.button),
        )

    st.markdown('<div class="v-header-divider"></div>', unsafe_allow_html=True)


def _kpi_html(
    label: str,
    value: str,
    sub: Optional[str] = None,
    tone: str = "",
    accent: str = "",
    animate: bool = False,
) -> str:
    sub_html = f'<div class="v-kpi-sub">{_e(sub)}</div>' if sub else ""
    cls = " ".join(p for p in ("v-kpi", tone, accent) if p)
    val_cls = "v-kpi-value v-countup" if animate else "v-kpi-value"
    data_attr = f' data-target="{_e(value)}"' if animate else ""
    return (
        f'<div class="{cls}"><div class="v-kpi-label">{_e(label)}</div>'
        f'<div class="{val_cls}"{data_attr}>{_e(value)}</div>{sub_html}</div>'
    )


def kpi(
    label: str,
    value: str,
    sub: Optional[str] = None,
    tone: str = "",
    accent: str = "",
) -> None:
    st.markdown(_kpi_html(label, value, sub, tone, accent), unsafe_allow_html=True)


def kpi_row(items: Sequence[Tuple], animate: bool = False) -> None:
    rid = f"vkpi_{uuid.uuid4().hex[:8]}"
    cards = "".join(_kpi_html(*item, animate=animate) for item in items)
    if not animate:
        st.markdown(f'<div class="v-kpi-grid">{cards}</div>', unsafe_allow_html=True)
        return

    st.html(
        f"""
        <div id="{rid}" class="v-kpi-grid v-reveal">{cards}</div>
        <script>
        (() => {{
            if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
            const root = document.getElementById("{rid}");
            if (!root) return;
            root.querySelectorAll(".v-countup").forEach(el => {{
                const target = el.getAttribute("data-target") || el.textContent;
                const m = target.match(/^([^0-9\\-+]*)([\\-+]?[0-9][0-9,]*(?:\\.[0-9]+)?)(.*)$/);
                if (!m || target.includes("e") || target.includes("E")) return;
                const prefix = m[1], numStr = m[2], suffix = m[3];
                const endVal = parseFloat(numStr.replace(/,/g, ""));
                if (!Number.isFinite(endVal)) return;
                const decimals = numStr.includes(".") ? numStr.split(".")[1].length : 0;
                const hasComma = numStr.includes(",");
                const start = performance.now();
                const dur = 520;
                const step = now => {{
                    const p = Math.min(1, (now - start) / dur);
                    const ease = 1 - Math.pow(1 - p, 3);
                    if (p >= 1) {{
                        el.textContent = target;
                        return;
                    }}
                    const cur = endVal * ease;
                    let fmt = cur.toFixed(decimals);
                    if (hasComma) {{
                        const parts = fmt.split(".");
                        parts[0] = parts[0].replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ",");
                        fmt = parts.join(".");
                    }}
                    el.textContent = prefix + fmt + suffix;
                    requestAnimationFrame(step);
                }};
                requestAnimationFrame(step);
            }});
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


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
        <div class="v-page-head v-reveal">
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


def table(
    rows: List[dict],
    columns: List[Tuple[str, str]],
    numeric_cols: Optional[Iterable[str]] = None,
    animate: bool = False,
) -> None:
    """Theme-consistent responsive financial table (adapts immediately to Light/Dark mode)."""
    num_set = set(numeric_cols or ())
    ths = "".join(
        f'<th class="{"num" if k in num_set else ""}">{_e(h)}</th>'
        for k, h in columns
    )
    trs = []
    for r in rows:
        tds = "".join(
            f'<td class="{"num" if k in num_set else ""}">{_e(r.get(k, ""))}</td>'
            for k, _ in columns
        )
        trs.append(f"<tr>{tds}</tr>")
    cls = "v-table-wrap v-reveal v-delay-2" if animate else "v-table-wrap"
    st.markdown(
        f'<div class="{cls}"><table class="v-table"><thead><tr>{ths}</tr></thead>'
        f'<tbody>{"".join(trs)}</tbody></table></div>',
        unsafe_allow_html=True,
    )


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
