"""Vega-Lite chart specifications (plain dicts; no Altair dependency)."""
from __future__ import annotations

from typing import Dict, List

from . import config as C

_FONT = "IBM Plex Sans, Segoe UI, sans-serif"


def _base(height: int = 300) -> dict:
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "width": "container",
        "height": height,
        "background": None,
        "config": {
            "view": {"stroke": None},
            "font": _FONT,
            "axis": {"labelColor": C.TEXT_2, "titleColor": C.TEXT_2, "gridColor": C.BORDER,
                     "domainColor": C.BORDER, "tickColor": C.BORDER, "labelFont": _FONT,
                     "titleFont": _FONT, "titleFontWeight": 500},
            "legend": {"labelColor": C.TEXT, "titleColor": C.TEXT_2, "labelFont": _FONT,
                       "titleFont": _FONT, "orient": "bottom"},
        },
    }


def allocation_donut(rows: List[Dict]) -> dict:
    """rows: [{ticker, weight}] already ranked (largest first)."""
    order = [r["ticker"] for r in rows]
    colors = [C.ALLOCATION_PALETTE[i % len(C.ALLOCATION_PALETTE)] for i in range(len(rows))]
    spec = _base(300)
    spec["data"] = {"values": rows}
    spec["mark"] = {"type": "arc", "innerRadius": 78, "stroke": C.WHITE, "strokeWidth": 2}
    spec["encoding"] = {
        "theta": {"field": "weight", "type": "quantitative", "stack": True},
        "color": {"field": "ticker", "type": "nominal", "sort": order,
                  "scale": {"domain": order, "range": colors},
                  "legend": {"title": None, "columns": 5, "symbolType": "square"}},
        "order": {"field": "rank", "type": "quantitative"},
        "tooltip": [{"field": "ticker", "title": "Asset"},
                    {"field": "weight", "title": "Weight", "format": ".2%"}],
    }
    return spec


def ranked_bars(rows: List[Dict], color: str) -> dict:
    order = [r["ticker"] for r in rows]
    spec = _base(max(180, 34 * len(rows) + 40))
    spec["data"] = {"values": rows}
    spec["encoding"] = {
        "y": {"field": "ticker", "type": "nominal", "sort": order, "title": None},
        "x": {"field": "weight", "type": "quantitative", "title": "Portfolio weight",
              "axis": {"format": ".0%"}},
    }
    spec["layer"] = [
        {"mark": {"type": "bar", "color": color, "cornerRadiusEnd": 2},
         "encoding": {"tooltip": [{"field": "ticker", "title": "Asset"},
                                  {"field": "weight", "title": "Weight", "format": ".2%"}]}},
        {"mark": {"type": "text", "align": "left", "dx": 4, "color": C.TEXT, "fontSize": 11},
         "encoding": {"text": {"field": "weight", "type": "quantitative", "format": ".1%"}}},
    ]
    return spec


def weights_comparison(rows: List[Dict], tickers: List[str]) -> dict:
    """rows: [{ticker, portfolio ('A'|'B'), weight}]"""
    spec = _base(340)
    spec["data"] = {"values": rows}
    spec["mark"] = {"type": "bar", "cornerRadiusEnd": 2}
    spec["encoding"] = {
        "x": {"field": "ticker", "type": "nominal", "sort": tickers, "title": None,
              "axis": {"labelAngle": -40}},
        "xOffset": {"field": "portfolio", "type": "nominal"},
        "y": {"field": "weight", "type": "quantitative", "title": "Portfolio weight",
              "axis": {"format": ".0%"}},
        "color": {"field": "portfolio", "type": "nominal", "title": None,
                  "scale": {"domain": ["Portfolio A (statistical)", "Portfolio B (machine learning)"],
                            "range": [C.COLOR_A, C.COLOR_B]}},
        "tooltip": [{"field": "ticker", "title": "Asset"}, {"field": "portfolio", "title": "Portfolio"},
                    {"field": "weight", "title": "Weight", "format": ".2%"}],
    }
    return spec


def two_line_chart(rows: List[Dict], y_title: str, y_format: str) -> dict:
    """rows: [{date, value, portfolio}] with portfolio names as in weights_comparison."""
    spec = _base(320)
    spec["data"] = {"values": rows}
    spec["mark"] = {"type": "line", "strokeWidth": 2, "interpolate": "monotone"}
    spec["encoding"] = {
        "x": {"field": "date", "type": "temporal", "title": None},
        "y": {"field": "value", "type": "quantitative", "title": y_title,
              "axis": {"format": y_format}, "scale": {"zero": False}},
        "color": {"field": "portfolio", "type": "nominal", "title": None,
                  "scale": {"domain": ["Portfolio A (statistical)", "Portfolio B (machine learning)"],
                            "range": [C.COLOR_A, C.COLOR_B]}},
        "tooltip": [{"field": "date", "type": "temporal", "title": "Date"},
                    {"field": "portfolio", "title": "Portfolio"},
                    {"field": "value", "title": y_title, "format": y_format}],
    }
    return spec
