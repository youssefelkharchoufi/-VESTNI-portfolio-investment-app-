"""Lecture de la corrélation et de la diversification (aide à l'interprétation)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _check_square(M: pd.DataFrame) -> None:
    if not isinstance(M, pd.DataFrame) or list(M.index) != list(M.columns):
        raise ValueError("expected a square DataFrame with identical row/column labels")


def top_correlated_pairs(corr: pd.DataFrame, n: int = 10, largest: bool = True) -> pd.DataFrame:
    """The n most (largest=True) or least correlated distinct pairs.
    Columns: asset_1, asset_2, correlation."""
    _check_square(corr)
    if n < 1:
        raise ValueError("n must be >= 1")
    i, j = np.triu_indices(len(corr), k=1)
    pairs = pd.DataFrame({"asset_1": corr.index[i], "asset_2": corr.columns[j],
                          "correlation": corr.to_numpy()[i, j]})
    return (pairs.sort_values("correlation", ascending=not largest, kind="stable")
                 .head(n).reset_index(drop=True))


def sector_correlation(corr: pd.DataFrame, sectors: pd.Series) -> pd.DataFrame:
    """Average pairwise correlation between sectors (off-diagonal) and within a sector
    (diagonal = mean over distinct pairs, NaN for a single-asset sector)."""
    _check_square(corr)
    sec = sectors.reindex(corr.index)
    if sec.isna().any():
        raise ValueError(f"no sector for: {list(sec.index[sec.isna()])}")
    names = sorted(sec.unique())
    C, lab = corr.to_numpy(), sec.to_numpy()
    out = pd.DataFrame(np.nan, index=names, columns=names)
    for a in names:
        ia = np.flatnonzero(lab == a)
        for b in names:
            block = C[np.ix_(ia, np.flatnonzero(lab == b))]
            if a != b:
                out.loc[a, b] = block.mean()
            elif len(ia) > 1:
                out.loc[a, b] = block[~np.eye(len(ia), dtype=bool)].mean()
    return out


def pair_portfolio_risk(cov: pd.DataFrame, asset_a: str, asset_b: str,
                        weight_a: float = 0.5) -> dict:
    """Risk of a two-asset portfolio from a covariance matrix (same horizon as `cov`).
    diversification_gain = 1 - vol_portfolio / vol_weighted_avg (0 if perfectly correlated)."""
    _check_square(cov)
    if asset_a == asset_b:
        raise ValueError("the two assets must be different")
    if not 0 < weight_a < 1:
        raise ValueError("weight_a must be strictly between 0 and 1")
    va, vb, cab = cov.loc[asset_a, asset_a], cov.loc[asset_b, asset_b], cov.loc[asset_a, asset_b]
    if va <= 0 or vb <= 0:
        raise ValueError("zero-variance asset")
    w, sa, sb = weight_a, np.sqrt(va), np.sqrt(vb)
    vol = float(np.sqrt(max(w * w * va + (1 - w) ** 2 * vb + 2 * w * (1 - w) * cab, 0.0)))
    avg = float(w * sa + (1 - w) * sb)
    return {"vol_a": float(sa), "vol_b": float(sb), "correlation": float(cab / (sa * sb)),
            "vol_portfolio": vol, "vol_weighted_avg": avg, "diversification_gain": 1 - vol / avg}
