"""Input validation shared by the statistics module. Errors are explicit, never silent."""
from __future__ import annotations

import numbers

import numpy as np
import pandas as pd

DEFAULT_MIN_OBS = 30


def check_horizon(horizon_days) -> int:
    """Horizon in trading days: integer >= 1 (bool and floats are rejected)."""
    if (isinstance(horizon_days, bool)
            or not isinstance(horizon_days, numbers.Integral)
            or horizon_days < 1):
        raise ValueError(f"horizon_days must be an integer >= 1, got {horizon_days!r}")
    return int(horizon_days)


def select_window(returns: pd.DataFrame, window) -> pd.DataFrame:
    """Last `window` rows of `returns` (None = everything). Never truncates silently."""
    if window is None:
        return returns
    if (isinstance(window, bool) or not isinstance(window, numbers.Integral)
            or window < 2):
        raise ValueError(f"window must be an integer >= 2 or None, got {window!r}")
    if window > len(returns):
        raise ValueError(
            f"window={window} exceeds the {len(returns)} available observations")
    return returns.iloc[-window:]


def check_returns(returns: pd.DataFrame, min_obs: int = DEFAULT_MIN_OBS) -> None:
    """Validate the `returns` contract: index = sorted unique dates, columns = unique
    tickers, numeric, finite, simple returns (> -1), at least `min_obs` rows."""
    if not isinstance(returns, pd.DataFrame):
        raise TypeError("returns must be a pandas DataFrame (index=dates, columns=tickers)")
    if returns.shape[1] == 0:
        raise ValueError("returns has no columns (no assets)")
    if min_obs < 2:
        raise ValueError("min_obs must be >= 2 (sample variance divides by n-1)")
    if len(returns) < min_obs:
        raise ValueError(f"need at least {min_obs} observations, got {len(returns)}")
    if returns.columns.duplicated().any():
        dup = list(returns.columns[returns.columns.duplicated()].unique())
        raise ValueError(f"duplicated asset identifiers: {dup}")
    if returns.index.has_duplicates:
        raise ValueError("duplicated dates in the index")
    if not returns.index.is_monotonic_increasing:
        raise ValueError("index must be sorted in increasing chronological order")
    bad = [str(c) for c, dt in returns.dtypes.items()
           if not pd.api.types.is_numeric_dtype(dt) or pd.api.types.is_bool_dtype(dt)]
    if bad:
        raise ValueError(f"non-numeric columns: {bad}")
    values = returns.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        n_nan, n_inf = int(np.isnan(values).sum()), int(np.isinf(values).sum())
        raise ValueError(f"returns must be finite (found {n_nan} NaN, {n_inf} inf)")
    if (values <= -1.0).any():
        raise ValueError("simple returns must be > -1 (a price cannot lose more than 100%)")


def prepare(returns, horizon_days, window, min_obs):
    """Common entry point: validate horizon, apply window, validate data.
    Returns (windowed DataFrame, horizon as int)."""
    h = check_horizon(horizon_days)
    if not isinstance(returns, pd.DataFrame):
        raise TypeError("returns must be a pandas DataFrame (index=dates, columns=tickers)")
    data = select_window(returns, window)
    check_returns(data, min_obs)
    return data, h
