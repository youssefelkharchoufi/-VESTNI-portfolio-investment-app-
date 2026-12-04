"""Pure helpers turning backend results into display rows (unit-tested)."""
from __future__ import annotations

from typing import Dict, List, Optional

from .formatting import allocate_capital


def allocation_rows(result, capital: float, sector_map: Optional[Dict[str, str]] = None) -> List[dict]:
    """Selected assets of one solver PortfolioResult, largest weight first."""
    ids = list(result.selected_asset_ids or [])
    weights = [float(w) for w in (result.selected_weights or [])]
    amounts = allocate_capital(weights, capital)
    order = sorted(range(len(ids)), key=lambda i: -weights[i])
    rows = []
    for rank, i in enumerate(order, start=1):
        rows.append({
            "rank": rank,
            "ticker": str(ids[i]),
            "sector": (sector_map or {}).get(str(ids[i]), "n/a"),
            "weight": weights[i],
            "amount": amounts[i],
        })
    return rows


def overlap(rows_a: List[dict], rows_b: List[dict]) -> dict:
    a = {r["ticker"] for r in rows_a}
    b = {r["ticker"] for r in rows_b}
    return {"common": sorted(a & b), "only_a": sorted(a - b), "only_b": sorted(b - a)}
