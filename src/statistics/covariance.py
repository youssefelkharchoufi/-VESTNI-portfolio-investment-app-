"""Historical covariance matrix (statistical, NOT predicted by ML)."""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ._checks import DEFAULT_MIN_OBS, prepare

METHODS = ("sample", "ledoit_wolf")


def sample_covariance(X: np.ndarray) -> np.ndarray:
    """Unbiased sample covariance (divides by n-1), exactly symmetric. X: (n, p)."""
    n = X.shape[0]
    Xc = X - X.mean(axis=0)
    S = Xc.T @ Xc / (n - 1)
    return (S + S.T) / 2.0


def assert_positive_semidefinite(M: np.ndarray, tol: float = 1e-10) -> None:
    """Raise if the smallest eigenvalue is below -tol * (largest |eigenvalue|)."""
    eig = np.linalg.eigvalsh(M)
    scale = max(float(np.abs(eig).max()), np.finfo(float).tiny)
    if eig.min() < -tol * scale:
        raise ValueError(f"covariance is not positive semi-definite (min eigenvalue {eig.min():.3e})")


def calculate_covariance(returns: pd.DataFrame, horizon_days: int = 20,
                         method: str = "sample", window: Optional[int] = None,
                         min_obs: int = DEFAULT_MIN_OBS) -> pd.DataFrame:
    """Covariance of horizon returns: Sigma_h = h * Sigma_daily (i.i.d. assumption).

    method="sample"      : 1/(n-1) sum (r_i - mean_i)(r_j - mean_j)   [default, baseline]
    method="ledoit_wolf" : shrinkage toward a scaled identity (sklearn LedoitWolf,
                           which uses the 1/n empirical covariance); the shrinkage
                           intensity is stored in result.attrs["shrinkage"].
    Output: DataFrame (tickers x tickers, same order as `returns`), symmetric, PSD.
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}, got {method!r}")
    data, h = prepare(returns, horizon_days, window, min_obs)
    X = data.to_numpy(dtype=float)
    shrinkage = None
    if method == "sample":
        S = sample_covariance(X)
    else:
        from sklearn.covariance import LedoitWolf
        lw = LedoitWolf().fit(X)
        S = lw.covariance_
        shrinkage = float(lw.shrinkage_)
    S = (S + S.T) / 2.0 * h
    assert_positive_semidefinite(S)
    cov = pd.DataFrame(S, index=data.columns, columns=data.columns)
    cov.attrs.update(method=method, shrinkage=shrinkage, horizon_days=h)
    return cov
