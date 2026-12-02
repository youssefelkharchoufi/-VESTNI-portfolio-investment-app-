"""Historical mean and volatility (Statistical path, Portfolio A)."""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ._checks import DEFAULT_MIN_OBS, prepare


def calculate_mean_returns(returns: pd.DataFrame, horizon_days: int = 1,
                           window: Optional[int] = None,
                           min_obs: int = DEFAULT_MIN_OBS) -> pd.Series:
    """mu_i = (1/n) * sum_t r_(i,t), scaled to the horizon: mu_h = h * mu_daily.

    Linear scaling (i.i.d. daily returns); the gap with compounding,
    (1+mu)^h - 1, is second order for daily returns of a few 1e-4.
    Output: Series "mu_stat", index = tickers of `returns` (same order).
    """
    data, h = prepare(returns, horizon_days, window, min_obs)
    mu = data.to_numpy(dtype=float).mean(axis=0) * h
    return pd.Series(mu, index=data.columns, name="mu_stat")


def calculate_volatility(returns: pd.DataFrame, horizon_days: int = 1,
                         window: Optional[int] = None,
                         min_obs: int = DEFAULT_MIN_OBS) -> pd.Series:
    """sigma_i = sqrt(Var_i) with Var = 1/(n-1) * sum (r - mean)^2,
    scaled to the horizon: sigma_h = sqrt(h) * sigma_daily. Series "volatility"."""
    data, h = prepare(returns, horizon_days, window, min_obs)
    sigma = data.to_numpy(dtype=float).std(axis=0, ddof=1) * np.sqrt(h)
    return pd.Series(sigma, index=data.columns, name="volatility")
