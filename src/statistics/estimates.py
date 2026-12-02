"""One-call entry point for the orchestrator / optimizer / dashboard."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from ._checks import DEFAULT_MIN_OBS, select_window
from .correlation import calculate_correlation
from .covariance import calculate_covariance
from .returns_statistics import calculate_mean_returns, calculate_volatility


@dataclass(frozen=True)
class StatisticalEstimates:
    mu_stat: pd.Series          # horizon expected returns (Portfolio A)
    volatility: pd.Series       # horizon volatility per asset
    covariance: pd.DataFrame    # horizon covariance (Sigma, both portfolios)
    correlation: pd.DataFrame   # daily-return correlation
    horizon_days: int
    n_obs: int                  # daily observations actually used
    start: pd.Timestamp         # first date used
    end: pd.Timestamp           # last date used (= decision date t)
    method: str


def compute_statistical_estimates(returns: pd.DataFrame, horizon_days: int = 20,
                                  window: Optional[int] = None, method: str = "sample",
                                  min_obs: int = DEFAULT_MIN_OBS) -> StatisticalEstimates:
    """Use only the rows of `returns` passed in (last `window` rows if given):
    for a decision at date t, pass returns.loc[:t] to avoid look-ahead."""
    mu = calculate_mean_returns(returns, horizon_days, window, min_obs)
    vol = calculate_volatility(returns, horizon_days, window, min_obs)
    cov = calculate_covariance(returns, horizon_days, method, window, min_obs)
    corr = calculate_correlation(returns, window, min_obs)
    used = select_window(returns, window)
    return StatisticalEstimates(mu, vol, cov, corr, int(horizon_days), len(used),
                                used.index[0], used.index[-1], method)
