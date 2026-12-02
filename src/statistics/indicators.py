"""Indicators for a user-chosen horizon of n trading days (default n = 20).

expected return  mu_n    = n * mean(daily returns)
volatility       sigma_n = sqrt(n) * std(daily returns, n-1)
covariance       Sigma_n = n * Cov(daily returns, n-1)
(i.i.d. daily returns assumption, same convention as compute_statistical_estimates).
Assets are also returned sorted by decreasing volatility. Order is the same for every n.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

from .estimates import compute_statistical_estimates

DEFAULT_N_DAYS = 20      # <- change here to change the default horizon in the code
MAX_N_DAYS = 1260        # same upper bound as the Excel input cell (~5 years)


def validate_n_days(n_days) -> int:
    """Return n as int, or raise ValueError with an explicit message (no silent fallback)."""
    if isinstance(n_days, bool) or not isinstance(n_days, (int, np.integer, float, np.floating)):
        raise ValueError(f"n_days must be a number, got {type(n_days).__name__}")
    if not np.isfinite(n_days) or float(n_days) != int(n_days):
        raise ValueError(f"n_days must be a whole number, got {n_days!r}")
    n = int(n_days)
    if not 1 <= n <= MAX_N_DAYS:
        raise ValueError(f"n_days must be between 1 and {MAX_N_DAYS}, got {n}")
    return n


@dataclass(frozen=True)
class NDayIndicators:
    n_days: int
    expected_return: pd.Series      # mu_n, same asset order as `returns`
    volatility: pd.Series           # sigma_n
    covariance: pd.DataFrame        # Sigma_n (all assets)
    sorted_assets: list             # tickers by decreasing volatility
    sorted_volatility: pd.Series    # volatilities in that order (index = sorted_assets)
    n_obs: int
    start: pd.Timestamp
    end: pd.Timestamp


def compute_n_day_indicators(returns: pd.DataFrame, n_days: int = DEFAULT_N_DAYS,
                             window: Optional[int] = None) -> NDayIndicators:
    n = validate_n_days(n_days)
    e = compute_statistical_estimates(returns, horizon_days=n, window=window)
    vol_sorted = e.volatility.sort_values(ascending=False, kind="stable")
    return NDayIndicators(n, e.mu_stat, e.volatility, e.covariance, list(vol_sorted.index),
                          vol_sorted, e.n_obs, e.start, e.end)
