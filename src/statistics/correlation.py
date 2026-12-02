"""Correlation matrix (heatmap, diversification analysis)."""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ._checks import DEFAULT_MIN_OBS, prepare
from .covariance import sample_covariance


def calculate_correlation(returns: pd.DataFrame, window: Optional[int] = None,
                          min_obs: int = DEFAULT_MIN_OBS) -> pd.DataFrame:
    """Corr(i,j) = Cov(i,j) / (sigma_i * sigma_j). Independent of the horizon.
    Symmetric, unit diagonal, values in [-1, 1]. Raises if an asset is constant."""
    data, _ = prepare(returns, 1, window, min_obs)
    S = sample_covariance(data.to_numpy(dtype=float))
    sd = np.sqrt(np.diag(S))
    if (sd == 0).any():
        const = list(data.columns[sd == 0])
        raise ValueError(f"zero-variance assets, correlation undefined: {const}")
    C = S / np.outer(sd, sd)
    C = np.clip((C + C.T) / 2.0, -1.0, 1.0)
    np.fill_diagonal(C, 1.0)
    return pd.DataFrame(C, index=data.columns, columns=data.columns)
