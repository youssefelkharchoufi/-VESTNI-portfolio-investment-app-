"""Animated, theme-consistent SVG financial charts + Vega-Lite JSON specs."""
from __future__ import annotations

import html
import json
import math
import uuid
from typing import Dict, List

import streamlit as st
import streamlit.components.v1 as components

from . import config as C

_FONT = "IBM Plex Sans, Segoe UI, sans-serif"

PORTFOLIO_A_LABEL = "Portfolio A — Statistical"
PORTFOLIO_B_LABEL = "Portfolio B — Machine Learning"


# =============================================================================
# Vega-Lite specifications (theme-aware & JSON-serialisable)
# =============================================================================

def _base(height: int = 300, mode: str = C.DEFAULT_THEME) -> dict:
    t = C.palette(mode)
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "width": "container",
        "height": height,
        "background": "transparent",
        "padding": {"top": 6, "right": 14, "bottom": 6, "left": 6},
        "config": {
            "view": {"stroke": None},
            "font": _FONT,
            "axis": {
                "labelColor": t["text_2"],
                "titleColor": t["text_2"],
                "gridColor": t["grid_line"],
                "domainColor": t["border"],
                "tickColor": t["border"],
                "labelFont": _FONT,
                "titleFont": _FONT,
                "titleFontWeight": 500,
                "labelFontSize": 11,
                "titleFontSize": 11,
                "titlePadding": 8,
            },
            "legend": {
                "labelColor": t["text"],
                "titleColor": t["text_2"],
                "labelFont": _FONT,
                "titleFont": _FONT,
                "labelFontSize": 11,
                "orient": "bottom",
                "padding": 8,
            },
        },
    }


def allocation_donut(rows: List[Dict], mode: str = C.DEFAULT_THEME) -> dict:
    t = C.palette(mode)
    order = [r["ticker"] for r in rows]
    pal = t["allocation_palette"]
    colors = [pal[i % len(pal)] for i in range(len(rows))]
    spec = _base(310, mode=mode)
    spec["data"] = {"values": rows}
    spec["mark"] = {
        "type": "arc",
        "innerRadius": 76,
        "outerRadius": 118,
        "stroke": t["surface"],
        "strokeWidth": 2.5,
    }
    spec["encoding"] = {
        "theta": {"field": "weight", "type": "quantitative", "stack": True},
        "color": {
            "field": "ticker",
            "type": "nominal",
            "sort": order,
            "scale": {"domain": order, "range": colors},
            "legend": {"title": None, "columns": 5, "symbolType": "circle", "symbolSize": 80},
        },
        "order": {"field": "rank", "type": "quantitative"},
        "tooltip": [
            {"field": "ticker", "title": "Asset"},
            {"field": "weight", "title": "Weight", "format": ".2%"},
        ],
    }
    return spec


def ranked_bars(rows: List[Dict], color: str, mode: str = C.DEFAULT_THEME) -> dict:
    t = C.palette(mode)
    order = [r["ticker"] for r in rows]
    max_w = max((float(r.get("weight", 0.0)) for r in rows), default=0.3)
    x_max = min(1.0, max(0.05, max_w * 1.18))
    spec = _base(max(210, 34 * len(rows) + 46), mode=mode)
    spec["data"] = {"values": rows}
    spec["encoding"] = {
        "y": {
            "field": "ticker",
            "type": "nominal",
            "sort": order,
            "title": None,
            "axis": {"labelFontWeight": 600, "labelColor": t["text"]},
        },
        "x": {
            "field": "weight",
            "type": "quantitative",
            "title": "Portfolio weight",
            "scale": {"domain": [0, x_max]},
            "axis": {"format": ".0%"},
        },
    }
    spec["layer"] = [
        {
            "mark": {"type": "bar", "color": color, "cornerRadiusEnd": 4, "height": 18},
            "encoding": {
                "tooltip": [
                    {"field": "ticker", "title": "Asset"},
                    {"field": "weight", "title": "Weight", "format": ".2%"},
                ]
            },
        },
        {
            "mark": {
                "type": "text",
                "align": "left",
                "dx": 6,
                "color": t["text"],
                "fontSize": 11,
                "fontWeight": 500,
            },
            "encoding": {"text": {"field": "weight", "type": "quantitative", "format": ".2%"}},
        },
    ]
    return spec


def weights_comparison(rows: List[Dict], tickers: List[str], mode: str = C.DEFAULT_THEME) -> dict:
    t = C.palette(mode)
    spec = _base(350, mode=mode)
    spec["data"] = {"values": rows}
    spec["mark"] = {"type": "bar", "cornerRadiusEnd": 3}
    spec["encoding"] = {
        "x": {
            "field": "ticker",
            "type": "nominal",
            "sort": tickers,
            "title": None,
            "axis": {"labelAngle": -38, "labelColor": t["text"]},
        },
        "xOffset": {"field": "portfolio", "type": "nominal"},
        "y": {
            "field": "weight",
            "type": "quantitative",
            "title": "Portfolio weight",
            "axis": {"format": ".0%"},
        },
        "color": {
            "field": "portfolio",
            "type": "nominal",
            "title": None,
            "scale": {
                "domain": [PORTFOLIO_A_LABEL, PORTFOLIO_B_LABEL],
                "range": [t["color_a"], t["color_b"]],
            },
        },
        "tooltip": [
            {"field": "ticker", "title": "Asset"},
            {"field": "portfolio", "title": "Portfolio"},
            {"field": "weight", "title": "Weight", "format": ".2%"},
        ],
    }
    return spec


def two_line_chart(
    rows: List[Dict],
    y_title: str,
    y_format: str,
    mode: str = C.DEFAULT_THEME,
) -> dict:
    t = C.palette(mode)
    spec = _base(320, mode=mode)
    spec["data"] = {"values": rows}
    spec["mark"] = {"type": "line", "strokeWidth": 2.2, "interpolate": "monotone"}
    spec["encoding"] = {
        "x": {"field": "date", "type": "temporal", "title": None},
        "y": {
            "field": "value",
            "type": "quantitative",
            "title": y_title,
            "axis": {"format": y_format},
            "scale": {"zero": False},
        },
        "color": {
            "field": "portfolio",
            "type": "nominal",
            "title": None,
            "scale": {
                "domain": [PORTFOLIO_A_LABEL, PORTFOLIO_B_LABEL],
                "range": [t["color_a"], t["color_b"]],
            },
        },
        "tooltip": [
            {"field": "date", "type": "temporal", "title": "Date", "format": "%Y-%m-%d"},
            {"field": "portfolio", "title": "Portfolio"},
            {"field": "value", "title": y_title, "format": y_format},
        ],
    }
    return spec


# =============================================================================
# Animated Pure-SVG Interactive Financial Charts
# =============================================================================

def _iframe_shell(t: dict, body_css: str, body_html: str, script_js: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
* {{ box-sizing: border-box; }}
html, body {{
    margin: 0;
    padding: 0;
    background: transparent;
    font-family: 'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif;
    color: {t["text"]};
    overflow: hidden;
}}
.vc-wrap {{
    position: relative;
    width: 100%;
    user-select: none;
}}
.vc-tip {{
    position: fixed;
    z-index: 9999;
    pointer-events: none;
    background: {t["tooltip_bg"]};
    color: #F5F5F2;
    border: 1px solid rgba(212, 175, 55, 0.45);
    border-radius: 7px;
    padding: 0.42rem 0.65rem;
    font-size: 12px;
    line-height: 1.4;
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.32);
    opacity: 0;
    transition: opacity 110ms ease;
    white-space: nowrap;
}}
.vc-tip strong {{ color: #E8D58A; }}
.vc-legend {{
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 6px 14px;
    margin-top: 8px;
    font-size: 12px;
    color: {t["text_2"]};
}}
.vc-leg-item {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-variant-numeric: tabular-nums lining-nums;
}}
.vc-dot {{
    width: 9px;
    height: 9px;
    border-radius: 50%;
    flex-shrink: 0;
}}
@keyframes vcGrowY {{
    from {{ transform: scaleY(0); opacity: 0.35; }}
    to {{ transform: scaleY(1); opacity: 1; }}
}}
@keyframes vcDrawPath {{
    from {{ stroke-dashoffset: 1000; }}
    to {{ stroke-dashoffset: 0; }}
}}
@media (prefers-reduced-motion: reduce) {{
    .vc-anim-y, .vc-anim-path, .vc-anim-slice {{
        animation: none !important;
        stroke-dashoffset: 0 !important;
        transform: none !important;
        opacity: 1 !important;
    }}
}}
{body_css}
</style>
</head>
<body>
{body_html}
<script>
const placeTip = (tip, e) => {{
    const vw = window.innerWidth, vh = window.innerHeight;
    const tw = tip.offsetWidth || 150, th = tip.offsetHeight || 54;
    let lx = e.clientX + 12, ty = e.clientY - th - 10;
    if (lx + tw > vw - 6) lx = Math.max(6, e.clientX - tw - 12);
    if (ty < 6) ty = Math.min(vh - th - 6, e.clientY + 14);
    tip.style.left = lx + "px";
    tip.style.top = ty + "px";
}};
{script_js}
</script>
</body>
</html>"""


def _fmt_money(v: float) -> str:
    return f"${v:,.2f}"


def _fmt_axis_money(v: float) -> str:
    av = abs(v)
    if av >= 1_000_000:
        return f"${v / 1_000_000:.2f}M"
    if av >= 1_000:
        return f"${v / 1_000:.0f}k"
    return f"${v:,.0f}"


def render_allocation_donut(rows: List[Dict], mode: str = C.DEFAULT_THEME, animate: bool = True) -> None:
    if not rows:
        return
    t = C.palette(mode)
    pal = t["allocation_palette"]
    cid = f"vc_donut_{uuid.uuid4().hex[:8]}"

    radius = 82.0
    circumference = 2.0 * math.pi * radius
    total_w = sum(float(r["weight"]) for r in rows) or 1.0

    circles = []
    legends = []
    keyframes = []
    cum_len = 0.0

    for i, r in enumerate(rows):
        w = float(r["weight"])
        frac = max(0.0, w / total_w)
        seg = frac * circumference
        color = pal[i % len(pal)]
        ticker = html.escape(str(r["ticker"]))
        sector = html.escape(str(r.get("sector", "n/a")))
        amt = _fmt_money(float(r.get("amount", 0.0))) if "amount" in r else ""
        tip = f"<strong>{ticker}</strong> · {sector}<br/>Weight: {w * 100:.2f}%"
        if amt:
            tip += f" · {amt}"

        anim_style = ""
        if animate:
            kf_name = f"vcSlice_{cid}_{i}"
            keyframes.append(
                f"@keyframes {kf_name} {{ from {{ stroke-dasharray: 0 {circumference:.2f}; opacity: 0.35; }} "
                f"to {{ stroke-dasharray: {seg:.2f} {circumference:.2f}; opacity: 1; }} }}"
            )
            delay = min(i * 45, 360)
            anim_style = f"animation: {kf_name} 680ms {delay}ms cubic-bezier(0.22, 1, 0.36, 1) both;"

        circles.append(
            f'<circle class="vc-slice vc-anim-slice" cx="130" cy="116" r="{radius}" '
            f'fill="none" stroke="{color}" stroke-width="28" '
            f'stroke-dasharray="{seg:.2f} {circumference:.2f}" '
            f'stroke-dashoffset="{-cum_len:.2f}" '
            f'transform="rotate(-90 130 116)" '
            f'data-tip="{html.escape(tip)}" '
            f'style="cursor:pointer; transition: stroke-width 140ms ease, opacity 140ms ease; {anim_style}" />'
        )
        cum_len += seg

        legends.append(
            f'<span class="vc-leg-item"><span class="vc-dot" style="background:{color}"></span>'
            f'<span><strong>{ticker}</strong> {w * 100:.1f}%</span></span>'
        )

    body_css = f"""
    {chr(10).join(keyframes)}
    #{cid} svg {{ display: block; margin: 0 auto; max-width: 260px; width: 100%; height: auto; }}
    #{cid}:has(.vc-slice:hover) .vc-slice:not(:hover) {{ opacity: 0.45 !important; }}
    #{cid} .vc-slice:hover {{ stroke-width: 33 !important; opacity: 1 !important; }}
    """
    body_html = f"""
    <div id="{cid}" class="vc-wrap">
        <svg viewBox="0 0 260 232" role="img" aria-label="Portfolio allocation donut chart">
            <circle cx="130" cy="116" r="{radius}" fill="none" stroke="{t['border_subtle']}" stroke-width="28" />
            {''.join(circles)}
            <text x="130" y="111" text-anchor="middle" fill="{t['text']}" font-size="22" font-weight="700">{len(rows)}</text>
            <text x="130" y="131" text-anchor="middle" fill="{t['text_2']}" font-size="11" font-weight="500">Selected Assets</text>
        </svg>
        <div class="vc-legend">{''.join(legends)}</div>
        <div class="vc-tip" id="{cid}_tip"></div>
    </div>
    """
    script_js = f"""
    const root = document.getElementById("{cid}");
    const tip = document.getElementById("{cid}_tip");
    root.querySelectorAll(".vc-slice").forEach(el => {{
        el.addEventListener("mousemove", e => {{
            tip.innerHTML = el.getAttribute("data-tip") || "";
            placeTip(tip, e);
            tip.style.opacity = "1";
        }});
        el.addEventListener("mouseleave", () => {{ tip.style.opacity = "0"; }});
    }});
    """
    legend_rows = max(1, math.ceil(len(rows) / 3))
    components.html(_iframe_shell(t, body_css, body_html, script_js), height=250 + legend_rows * 22, scrolling=False)


def render_ranked_bars(
    rows: List[Dict],
    color_role: str = "a",
    mode: str = C.DEFAULT_THEME,
    animate: bool = True,
) -> None:
    if not rows:
        return
    t = C.palette(mode)
    bar_color = t["color_a"] if color_role == "a" else t["color_b"]
    cid = f"vc_bars_{uuid.uuid4().hex[:8]}"
    max_w = max((float(r["weight"]) for r in rows), default=0.3) or 0.3

    bar_rows = []
    for i, r in enumerate(rows):
        w = float(r["weight"])
        pct_width = max(1.5, min(100.0, (w / max_w) * 100.0))
        ticker = html.escape(str(r["ticker"]))
        sector = html.escape(str(r.get("sector", "n/a")))
        amt = _fmt_money(float(r.get("amount", 0.0))) if "amount" in r else ""
        tip = f"<strong>{ticker}</strong> · {sector}<br/>Weight: {w * 100:.2f}%"
        if amt:
            tip += f" · {amt}"

        anim_cls = "vc-anim-x" if animate else ""
        delay = min(i * 35, 320)
        anim_style = (
            f"transform-origin: left center; animation: vcGrowX 560ms {delay}ms cubic-bezier(0.22, 1, 0.36, 1) both;"
            if animate
            else ""
        )
        bar_rows.append(
            f'<div class="vc-bar-row" data-tip="{html.escape(tip)}">'
            f'<span class="vc-bar-tk">{ticker}</span>'
            f'<div class="vc-bar-track">'
            f'<div class="vc-bar-fill {anim_cls}" style="width:{pct_width:.2f}%; background:{bar_color}; {anim_style}"></div>'
            f'</div>'
            f'<span class="vc-bar-val">{w * 100:.2f}%</span>'
            f'</div>'
        )

    html_doc = f"""
    <style>
    @keyframes vcGrowX {{
        from {{ transform: scaleX(0); opacity: 0.35; }}
        to {{ transform: scaleX(1); opacity: 1; }}
    }}
    #{cid} {{ position: relative; width: 100%; font-family: 'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif; user-select: none; }}
    #{cid} .vc-bars {{ display: flex; flex-direction: column; gap: 0.56rem; padding: 0.25rem 0.1rem; }}
    #{cid} .vc-bar-row {{
        display: grid; grid-template-columns: 56px 1fr 56px; align-items: center;
        gap: 0.65rem; padding: 0.2rem 0.3rem; border-radius: 6px; transition: background-color 130ms ease; cursor: pointer;
    }}
    #{cid} .vc-bar-row:hover {{ background: {t['surface_alt']}; }}
    #{cid} .vc-bar-tk {{ font-size: 0.8rem; font-weight: 600; color: {t['text']}; }}
    #{cid} .vc-bar-track {{ width: 100%; height: 15px; border-radius: 4px; background: {t['surface_alt']}; overflow: hidden; }}
    #{cid} .vc-bar-fill {{ height: 100%; border-radius: 4px; }}
    #{cid} .vc-bar-val {{ text-align: right; font-size: 0.8rem; font-weight: 600; color: {t['text']}; font-variant-numeric: tabular-nums lining-nums; }}
    #{cid} .vc-tip {{
        position: fixed; z-index: 999999; pointer-events: none; background: {t['tooltip_bg']}; color: #F5F5F2;
        border: 1px solid rgba(212, 175, 55, 0.45); border-radius: 7px; padding: 0.42rem 0.65rem; font-size: 0.78rem;
        line-height: 1.4; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35); opacity: 0; transition: opacity 110ms ease; white-space: nowrap;
    }}
    #{cid} .vc-tip strong {{ color: #E8D58A; }}
    @media (prefers-reduced-motion: reduce) {{ #{cid} .vc-anim-x {{ animation: none !important; transform: none !important; }} }}
    </style>
    <div id="{cid}">
        <div class="vc-bars">{''.join(bar_rows)}</div>
        <div class="vc-tip" id="{cid}_tip"></div>
    </div>
    <script>
    (() => {{
        const root = document.getElementById("{cid}");
        const tip = document.getElementById("{cid}_tip");
        if (!root || !tip) return;
        root.querySelectorAll(".vc-bar-row").forEach(el => {{
            el.addEventListener("mousemove", e => {{
                tip.innerHTML = el.getAttribute("data-tip") || "";
                tip.style.left = (e.clientX + 12) + "px";
                tip.style.top = (e.clientY - 38) + "px";
                tip.style.opacity = "1";
            }});
            el.addEventListener("mouseleave", () => {{ tip.style.opacity = "0"; }});
        }});
    }})();
    </script>
    """
    st.html(html_doc, unsafe_allow_javascript=True)


def render_weights_comparison(
    wa: Dict[str, float],
    wb: Dict[str, float],
    tickers: List[str],
    mode: str = C.DEFAULT_THEME,
    animate: bool = True,
) -> None:
    if not tickers:
        return
    t = C.palette(mode)
    cid = f"vc_cmp_{uuid.uuid4().hex[:8]}"

    W, H = 740, 275
    pad_l, pad_r, pad_t, pad_b = 44, 16, 16, 54
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    max_w = max([wa.get(tk, 0.0) for tk in tickers] + [wb.get(tk, 0.0) for tk in tickers] + [0.05])
    y_top = max(0.10, math.ceil(max_w * 20.0) / 20.0)

    grid_svg = []
    for k in range(5):
        val = (y_top * k) / 4.0
        y = pad_t + plot_h - (val / y_top) * plot_h
        grid_svg.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{W - pad_r}" y2="{y:.1f}" stroke="{t["grid_line"]}" stroke-width="1" />'
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" fill="{t["text_2"]}" font-size="11">{val * 100:.0f}%</text>'
        )

    n = len(tickers)
    slot = plot_w / n
    bar_w = max(6.0, min(20.0, slot * 0.34))
    gap = max(2.0, bar_w * 0.18)

    bars_svg = []
    for i, tk in enumerate(tickers):
        va = float(wa.get(tk, 0.0))
        vb = float(wb.get(tk, 0.0))
        cx = pad_l + slot * (i + 0.5)
        ha = (va / y_top) * plot_h
        hb = (vb / y_top) * plot_h
        ya = pad_t + plot_h - ha
        yb = pad_t + plot_h - hb
        xa = cx - bar_w - gap * 0.5
        xb = cx + gap * 0.5

        tip = (
            f"<strong>{html.escape(tk)}</strong><br/>"
            f"Statistical (A): {va * 100:.2f}%<br/>"
            f"ML (B): {vb * 100:.2f}%<br/>"
            f"Diff (B − A): {(vb - va) * 100:+.2f} pp"
        )
        delay = min(i * 28, 340)
        anim_cls = "vc-anim-y" if animate else ""
        anim_style = (
            f"transform-box: fill-box; transform-origin: bottom; "
            f"animation: vcGrowY 560ms {delay}ms cubic-bezier(0.22, 1, 0.36, 1) both;"
            if animate
            else ""
        )

        bars_svg.append(
            f'<g class="vc-cmp-grp" data-tip="{html.escape(tip)}" style="cursor:pointer;">'
            f'<rect x="{cx - slot * 0.46:.1f}" y="{pad_t}" width="{slot * 0.92:.1f}" height="{plot_h}" fill="transparent" />'
            f'<rect class="{anim_cls}" x="{xa:.1f}" y="{ya:.1f}" width="{bar_w:.1f}" height="{max(0.0, ha):.1f}" rx="2" fill="{t["color_a"]}" style="{anim_style}" />'
            f'<rect class="{anim_cls}" x="{xb:.1f}" y="{yb:.1f}" width="{bar_w:.1f}" height="{max(0.0, hb):.1f}" rx="2" fill="{t["color_b"]}" style="{anim_style}" />'
            f'<text x="{cx:.1f}" y="{pad_t + plot_h + 18}" text-anchor="middle" fill="{t["text"]}" '
            f'font-size="11" font-weight="600" transform="rotate(-26 {cx:.1f} {pad_t + plot_h + 18})">{html.escape(tk)}</text>'
            f'</g>'
        )

    body_css = f"""
    #{cid} svg {{ display: block; width: 100%; height: auto; max-height: 280px; }}
    #{cid} .vc-cmp-grp:hover rect[rx="2"] {{ filter: brightness(1.12); }}
    """
    body_html = f"""
    <div id="{cid}" class="vc-wrap">
        <svg viewBox="0 0 {W} {H}" role="img" aria-label="Side-by-side portfolio weights comparison">
            {''.join(grid_svg)}
            <line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{W - pad_r}" y2="{pad_t + plot_h}" stroke="{t['border']}" stroke-width="1" />
            {''.join(bars_svg)}
        </svg>
        <div class="vc-legend">
            <span class="vc-leg-item"><span class="vc-dot" style="background:{t['color_a']}"></span>{PORTFOLIO_A_LABEL}</span>
            <span class="vc-leg-item"><span class="vc-dot" style="background:{t['color_b']}"></span>{PORTFOLIO_B_LABEL}</span>
        </div>
        <div class="vc-tip" id="{cid}_tip"></div>
    </div>
    """
    script_js = f"""
    const root = document.getElementById("{cid}");
    const tip = document.getElementById("{cid}_tip");
    root.querySelectorAll(".vc-cmp-grp").forEach(el => {{
        el.addEventListener("mousemove", e => {{
            tip.innerHTML = el.getAttribute("data-tip") || "";
            placeTip(tip, e);
            tip.style.opacity = "1";
        }});
        el.addEventListener("mouseleave", () => {{ tip.style.opacity = "0"; }});
    }});
    """
    components.html(_iframe_shell(t, body_css, body_html, script_js), height=320, scrolling=False)


def render_two_line_chart(
    dates: List[str],
    vals_a: List[float],
    vals_b: List[float],
    y_kind: str = "money",
    mode: str = C.DEFAULT_THEME,
    animate: bool = True,
) -> None:
    if not dates or not vals_a or not vals_b:
        return
    t = C.palette(mode)
    cid = f"vc_line_{uuid.uuid4().hex[:8]}"

    n = min(len(dates), len(vals_a), len(vals_b))
    dates = dates[:n]
    vals_a = [float(x) for x in vals_a[:n]]
    vals_b = [float(x) for x in vals_b[:n]]

    all_v = vals_a + vals_b
    vmin, vmax = min(all_v), max(all_v)
    if math.isclose(vmin, vmax):
        vmin -= 0.05
        vmax += 0.05
    pad = (vmax - vmin) * 0.08
    y0, y1 = vmin - pad, vmax + pad

    W, H = 640, 260
    pad_l, pad_r, pad_t, pad_b = 58, 14, 14, 34
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    def sx(i: int) -> float:
        return pad_l if n <= 1 else pad_l + (i / (n - 1)) * plot_w

    def sy(v: float) -> float:
        return pad_t + plot_h - ((v - y0) / (y1 - y0)) * plot_h

    fmt_y = _fmt_axis_money if y_kind == "money" else (lambda v: f"{v * 100:.0f}%")
    fmt_tip = _fmt_money if y_kind == "money" else (lambda v: f"{v * 100:.2f}%")

    grid_svg = []
    for k in range(5):
        val = y0 + ((y1 - y0) * k) / 4.0
        yy = sy(val)
        grid_svg.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{W - pad_r}" y2="{yy:.1f}" stroke="{t["grid_line"]}" stroke-width="1" />'
            f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" text-anchor="end" fill="{t["text_2"]}" font-size="10.5">{html.escape(fmt_y(val))}</text>'
        )

    x_idxs = sorted({0, n // 3, (2 * n) // 3, n - 1})
    x_labels = []
    for idx in x_idxs:
        xx = sx(idx)
        lbl = str(dates[idx])[:10]
        anchor = "start" if idx == 0 else ("end" if idx == n - 1 else "middle")
        x_labels.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 20}" text-anchor="{anchor}" fill="{t["text_2"]}" font-size="10.5">{html.escape(lbl)}</text>'
        )

    pts_a = " ".join(f"{'M' if i == 0 else 'L'}{sx(i):.2f},{sy(v):.2f}" for i, v in enumerate(vals_a))
    pts_b = " ".join(f"{'M' if i == 0 else 'L'}{sx(i):.2f},{sy(v):.2f}" for i, v in enumerate(vals_b))

    anim_cls = "vc-anim-path" if animate else ""
    path_style_a = (
        "stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: vcDrawPath 920ms cubic-bezier(0.22, 1, 0.36, 1) forwards;"
        if animate
        else ""
    )
    path_style_b = (
        "stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: vcDrawPath 920ms 110ms cubic-bezier(0.22, 1, 0.36, 1) forwards;"
        if animate
        else ""
    )

    payload = json.dumps(
        [
            {"d": str(dates[i])[:10], "a": fmt_tip(vals_a[i]), "b": fmt_tip(vals_b[i]), "x": round(sx(i), 2), "ya": round(sy(vals_a[i]), 2), "yb": round(sy(vals_b[i]), 2)}
            for i in range(n)
        ]
    )

    body_css = f"#{cid} svg {{ display: block; width: 100%; height: auto; max-height: 265px; }}"
    body_html = f"""
    <div id="{cid}" class="vc-wrap">
        <svg viewBox="0 0 {W} {H}" role="img" aria-label="Time series comparison chart">
            {''.join(grid_svg)}
            {''.join(x_labels)}
            <line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{W - pad_r}" y2="{pad_t + plot_h}" stroke="{t['border']}" stroke-width="1" />
            <path class="{anim_cls}" pathLength="1000" d="{pts_a}" fill="none" stroke="{t['color_a']}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" style="{path_style_a}" />
            <path class="{anim_cls}" pathLength="1000" d="{pts_b}" fill="none" stroke="{t['color_b']}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" style="{path_style_b}" />
            <line id="{cid}_xhair" x1="0" y1="{pad_t}" x2="0" y2="{pad_t + plot_h}" stroke="{t['text_muted']}" stroke-width="1" stroke-dasharray="3 3" opacity="0" />
            <circle id="{cid}_da" cx="0" cy="0" r="4" fill="{t['color_a']}" stroke="{t['surface']}" stroke-width="1.5" opacity="0" />
            <circle id="{cid}_db" cx="0" cy="0" r="4" fill="{t['color_b']}" stroke="{t['surface']}" stroke-width="1.5" opacity="0" />
            <rect id="{cid}_hit" x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" fill="transparent" style="cursor:crosshair;" />
        </svg>
        <div class="vc-legend">
            <span class="vc-leg-item"><span class="vc-dot" style="background:{t['color_a']}"></span>{PORTFOLIO_A_LABEL}</span>
            <span class="vc-leg-item"><span class="vc-dot" style="background:{t['color_b']}"></span>{PORTFOLIO_B_LABEL}</span>
        </div>
        <div class="vc-tip" id="{cid}_tip"></div>
    </div>
    """
    script_js = f"""
    const pts = {payload};
    const hit = document.getElementById("{cid}_hit");
    const xhair = document.getElementById("{cid}_xhair");
    const da = document.getElementById("{cid}_da");
    const db = document.getElementById("{cid}_db");
    const tip = document.getElementById("{cid}_tip");
    const svg = hit ? hit.ownerSVGElement : null;
    if (hit && svg && pts.length) {{
        hit.addEventListener("mousemove", e => {{
            const rect = svg.getBoundingClientRect();
            const svgX = ((e.clientX - rect.left) / rect.width) * {W};
            const rel = Math.max(0, Math.min(1, (svgX - {pad_l}) / {plot_w}));
            const idx = Math.round(rel * (pts.length - 1));
            const p = pts[idx];
            xhair.setAttribute("x1", p.x); xhair.setAttribute("x2", p.x); xhair.setAttribute("opacity", "1");
            da.setAttribute("cx", p.x); da.setAttribute("cy", p.ya); da.setAttribute("opacity", "1");
            db.setAttribute("cx", p.x); db.setAttribute("cy", p.yb); db.setAttribute("opacity", "1");
            tip.innerHTML = "<strong>" + p.d + "</strong><br/>A (Stat): " + p.a + "<br/>B (ML): " + p.b;
            placeTip(tip, e);
            tip.style.opacity = "1";
        }});
        hit.addEventListener("mouseleave", () => {{
            xhair.setAttribute("opacity", "0");
            da.setAttribute("opacity", "0");
            db.setAttribute("opacity", "0");
            tip.style.opacity = "0";
        }});
    }}
    """
    components.html(_iframe_shell(t, body_css, body_html, script_js), height=300, scrolling=False)
