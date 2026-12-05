"""Vega-Lite chart specifications for VESTNI dark wealth-management surfaces."""
from __future__ import annotations

from typing import Dict, List

from . import config as C

_FONT = "IBM Plex Sans, Segoe UI, sans-serif"

PORTFOLIO_A_LABEL = "Portfolio A — Statistical"
PORTFOLIO_B_LABEL = "Portfolio B — Machine Learning"


def _base(height: int = 300) -> dict:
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
                "labelColor": C.TEXT_SECONDARY,
                "titleColor": C.TEXT_SECONDARY,
                "gridColor": C.BORDER_SUBTLE,
                "domainColor": C.BORDER,
                "tickColor": C.BORDER,
                "labelFont": _FONT,
                "titleFont": _FONT,
                "titleFontWeight": 500,
                "labelFontSize": 11,
                "titleFontSize": 11,
                "titlePadding": 8,
            },
            "legend": {
                "labelColor": C.TEXT_PRIMARY,
                "titleColor": C.TEXT_SECONDARY,
                "labelFont": _FONT,
                "titleFont": _FONT,
                "labelFontSize": 11,
                "orient": "bottom",
                "padding": 8,
            },
        },
    }


def allocation_donut(rows: List[Dict]) -> dict:
    """rows: [{ticker, weight, rank, ...}] already ranked largest first."""
    order = [r["ticker"] for r in rows]
    colors = [C.ALLOCATION_PALETTE[i % len(C.ALLOCATION_PALETTE)] for i in range(len(rows))]
    spec = _base(310)
    spec["data"] = {"values": rows}
    spec["mark"] = {
        "type": "arc",
        "innerRadius": 76,
        "outerRadius": 118,
        "stroke": C.SURFACE_DARK,
        "strokeWidth": 2.5,
    }
    tooltip = [
        {"field": "ticker", "title": "Asset"},
        {"field": "weight", "title": "Weight", "format": ".2%"},
    ]
    if rows and "amount" in rows[0]:
        tooltip.append({"field": "amount", "title": "Allocation (USD)", "format": "$,.2f"})
    if rows and "sector" in rows[0]:
        tooltip.append({"field": "sector", "title": "Sector"})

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
        "tooltip": tooltip,
    }
    return spec


def ranked_bars(rows: List[Dict], color: str) -> dict:
    """Horizontal ranked asset weight distribution."""
    order = [r["ticker"] for r in rows]
    max_w = max((float(r.get("weight", 0.0)) for r in rows), default=0.3)
    x_max = min(1.0, max(0.05, max_w * 1.18))
    spec = _base(max(210, 34 * len(rows) + 46))
    spec["data"] = {"values": rows}
    spec["encoding"] = {
        "y": {
            "field": "ticker",
            "type": "nominal",
            "sort": order,
            "title": None,
            "axis": {"labelFontWeight": 600, "labelColor": C.TEXT_PRIMARY},
        },
        "x": {
            "field": "weight",
            "type": "quantitative",
            "title": "Portfolio weight",
            "scale": {"domain": [0, x_max]},
            "axis": {"format": ".0%"},
        },
    }
    tooltip = [
        {"field": "ticker", "title": "Asset"},
        {"field": "weight", "title": "Weight", "format": ".2%"},
    ]
    if rows and "amount" in rows[0]:
        tooltip.append({"field": "amount", "title": "Allocation (USD)", "format": "$,.2f"})

    spec["layer"] = [
        {
            "mark": {"type": "bar", "color": color, "cornerRadiusEnd": 4, "height": 18},
            "encoding": {"tooltip": tooltip},
        },
        {
            "mark": {
                "type": "text",
                "align": "left",
                "dx": 6,
                "color": C.TEXT_PRIMARY,
                "fontSize": 11,
                "fontWeight": 500,
            },
            "encoding": {"text": {"field": "weight", "type": "quantitative", "format": ".2%"}},
        },
    ]
    return spec


def weights_comparison(rows: List[Dict], tickers: List[str]) -> dict:
    """Grouped bar chart comparing Portfolio A and Portfolio B weights."""
    spec = _base(350)
    spec["data"] = {"values": rows}
    spec["mark"] = {"type": "bar", "cornerRadiusEnd": 3}
    spec["encoding"] = {
        "x": {
            "field": "ticker",
            "type": "nominal",
            "sort": tickers,
            "title": None,
            "axis": {"labelAngle": -38, "labelColor": C.TEXT_PRIMARY},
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
                "range": [C.COLOR_A, C.COLOR_B],
            },
        },
        "tooltip": [
            {"field": "ticker", "title": "Asset"},
            {"field": "portfolio", "title": "Portfolio"},
            {"field": "weight", "title": "Weight", "format": ".2%"},
        ],
    }
    return spec


def two_line_chart(rows: List[Dict], y_title: str, y_format: str) -> dict:
    """Time-series comparison for realized wealth path or drawdown."""
    spec = _base(320)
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
                "range": [C.COLOR_A, C.COLOR_B],
            },
        },
        "tooltip": [
            {"field": "date", "type": "temporal", "title": "Date", "format": "%Y-%m-%d"},
            {"field": "portfolio", "title": "Portfolio"},
            {"field": "value", "title": y_title, "format": y_format},
        ],
    }
    return spec
