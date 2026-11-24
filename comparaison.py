
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

__all__ = [
    "ComparisonConfig",
    "ComparisonInputError",
    "MetricUnavailableError",
    "HistoricalReturns",
    "PortfolioPerformance",
    "PerformanceComparison",
    "METRIC_NAMES",
    "compare_portfolios",
    "compare_from_solver_result",
    "load_returns_from_excel",
    "realized_return",
    "realized_volatility",
    "sharpe_ratio",
    "periodic_risk_free_rate",
    "wealth_path",
    "drawdown_series",
    "max_drawdown",
    "empirical_var_cvar",
    "value_at_risk",
    "conditional_value_at_risk",
    "assess_out_of_sample",
]


# ============================================================
# 1. IMPORTS AND MODULE CONFIGURATION
# ============================================================

#: The six official dashboard metrics, in display order. Do not extend.
METRIC_NAMES: Tuple[str, ...] = (
    "realized_return",
    "realized_volatility",
    "sharpe_ratio",
    "max_drawdown",
    "var_95",
    "cvar_95",
)

#: Direction used to read A - B. For max_drawdown, var_95 and cvar_95 the stored
#: values are NEGATIVE returns, so "closer to zero" is the same as "higher".
HIGHER_IS_BETTER: Dict[str, bool] = {
    "realized_return": True,
    "realized_volatility": False,
    "sharpe_ratio": True,
    "max_drawdown": True,
    "var_95": True,
    "cvar_95": True,
}

METRIC_INTERPRETATION: Dict[str, str] = {
    "realized_return": "Higher is better. A - B > 0 favours A.",
    "realized_volatility": "Lower is better. A - B < 0 favours A.",
    "sharpe_ratio": "Higher is better. A - B > 0 favours A.",
    "max_drawdown": "Values are negative; closer to zero is better. A - B > 0 favours A.",
    "var_95": "Values are negative returns; closer to zero is better. A - B > 0 favours A.",
    "cvar_95": "Values are negative returns; closer to zero is better. A - B > 0 favours A.",
}

PORTFOLIO_A_DISPLAY_NAME = "Statistical Portfolio"
PORTFOLIO_B_DISPLAY_NAME = "ML Portfolio"

PERIODS_PER_YEAR: Dict[str, int] = {"monthly": 12, "daily": 252}
EXCEL_RETURN_SHEETS: Dict[str, str] = {"monthly": "Returns_Monthly", "daily": "Returns_Daily"}

REBALANCING_DESCRIPTION: Dict[str, str] = {
    "monthly": ("Fixed target weights restored every month (monthly rebalancing): "
                "R_p,t = w' R_t for each monthly return R_t. No buy-and-hold drift."),
    "daily": ("Fixed target weights restored every trading day (daily rebalancing): "
              "R_p,t = w' R_t for each daily return R_t. No buy-and-hold drift."),
}

#: Tail probability of VaR/CVaR 95 %.
TAIL_PROBABILITY = 0.05
#: Variance of excess returns below this is treated as zero (Sharpe undefined).
ZERO_VARIANCE_TOLERANCE = 1e-14
#: |A - B| at or below this is reported as a tie.
TIE_TOLERANCE = 1e-12
#: A median |return| above this suggests percent units were passed as decimals.
PERCENT_UNITS_SUSPICION_LEVEL = 0.5
#: Fewer tail observations than this -> warning that the tail estimate is noisy.
NOISY_TAIL_OBSERVATIONS = 5
MAX_LISTED_EXCLUDED_DATES = 100
#: Plausible median gap (calendar days) between consecutive observations.
MONTHLY_MEDIAN_GAP_DAYS = (27, 32)
DAILY_MAX_MEDIAN_GAP_DAYS = 4

SURVIVORSHIP_NOTE = ("The dataset README documents survivorship bias (universe = current large "
                     "caps); it affects Portfolio A and B alike but inflates absolute returns.")


class ComparisonInputError(ValueError):
    """Raised when the inputs cannot support a correct, fair comparison."""


class MetricUnavailableError(ValueError):
    """Raised by a metric function when it cannot be computed (reason in message)."""


@dataclass(frozen=True)
class ComparisonConfig:

    frequency: str = "monthly"
    annualize: bool = True
    risk_free_rate_annual: float = 0.0
    evaluation_start: Optional[Any] = None
    evaluation_end: Optional[Any] = None
    training_end_stat: Optional[Any] = None
    training_end_ml: Optional[Any] = None
    training_end_covariance: Optional[Any] = None
    ml_label_embargo_days: int = 28
    return_units: str = "decimal"
    weight_tolerance: float = 1e-6
    unselected_weight_tolerance: float = 1e-5
    min_tail_observations: int = 20
    benchmark_tickers: Tuple[str, ...] = ("SPY",)
    include_series: bool = True

    def __post_init__(self) -> None:
        if self.frequency not in PERIODS_PER_YEAR:
            raise ComparisonInputError(
                f"frequency must be one of {sorted(PERIODS_PER_YEAR)}; got {self.frequency!r}.")
        if not isinstance(self.annualize, bool):
            raise ComparisonInputError("annualize must be a bool.")
        if not isinstance(self.include_series, bool):
            raise ComparisonInputError("include_series must be a bool.")
        _validate_risk_free_rate(self.risk_free_rate_annual)
        if self.return_units not in ("decimal", "percent"):
            raise ComparisonInputError(
                f"return_units must be 'decimal' or 'percent'; got {self.return_units!r}.")
        for name in ("evaluation_start", "evaluation_end", "training_end_stat",
                     "training_end_ml", "training_end_covariance"):
            value = getattr(self, name)
            if value is not None:
                _to_timestamp(value, name)
        if self.evaluation_start is not None and self.evaluation_end is not None:
            if _to_timestamp(self.evaluation_start, "evaluation_start") > _to_timestamp(
                    self.evaluation_end, "evaluation_end"):
                raise ComparisonInputError("evaluation_start must not be after evaluation_end.")
        for name in ("ml_label_embargo_days", "min_tail_observations"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < 0:
                raise ComparisonInputError(f"{name} must be a non-negative integer; got {value!r}.")
        if self.min_tail_observations < 1:
            raise ComparisonInputError("min_tail_observations must be >= 1.")
        for name in ("weight_tolerance", "unselected_weight_tolerance"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value <= 0):
                raise ComparisonInputError(f"{name} must be a positive finite number; got {value!r}.")
        if isinstance(self.benchmark_tickers, str):
            raise ComparisonInputError("benchmark_tickers must be a sequence of tickers.")

    @property
    def periods_per_year(self) -> int:
        return PERIODS_PER_YEAR[self.frequency]


# ============================================================
# 2. DATA VALIDATION AND INPUT NORMALIZATION
# ============================================================

def _to_timestamp(value: Any, name: str) -> pd.Timestamp:
    """Convert to a timezone-naive Timestamp or raise a clear error."""
    try:
        stamp = pd.Timestamp(value)
    except Exception as exc:
        raise ComparisonInputError(f"{name}={value!r} is not a valid date: {exc}") from exc
    if pd.isna(stamp):
        raise ComparisonInputError(f"{name}={value!r} is not a valid date.")
    if stamp.tzinfo is not None:
        raise ComparisonInputError(f"{name} must be timezone-naive; got {value!r}.")
    return stamp


def _validate_risk_free_rate(rate: Any) -> float:
    """The annual risk-free rate must be a finite real number strictly above -100 %."""
    if isinstance(rate, (bool, np.bool_)) or not isinstance(rate, (int, float, np.integer, np.floating)):
        raise ComparisonInputError(
            f"risk_free_rate_annual must be a real number; got {type(rate).__name__}.")
    value = float(rate)
    if not math.isfinite(value) or value <= -1.0:
        raise ComparisonInputError(
            f"risk_free_rate_annual must be finite and > -1 (annual decimal); got {value}.")
    return value


@dataclass
class HistoricalReturns:
    """
    Historical simple returns plus provenance metadata.

    returns : DataFrame, DatetimeIndex (ascending, unique), one column per ticker.
    frequency : declared frequency ('monthly'/'daily') or None if unknown. If set
        it must match ``ComparisonConfig.frequency`` (no frequency mixing).
    benchmark_tickers : tickers that are NOT investable (e.g. SPY).
    synthetic_tickers : tickers whose history is simulated, not market data.
    universe_metadata_supplied : False for a bare DataFrame (synthetic/benchmark
        status then cannot be checked and a warning is issued).
    partial_final_period_dates : observation dates known to cover an incomplete
        period (e.g. a month-end label later than the last trading day).
    """

    returns: pd.DataFrame
    frequency: Optional[str] = None
    benchmark_tickers: Tuple[str, ...] = ()
    synthetic_tickers: Tuple[str, ...] = ()
    universe_metadata_supplied: bool = True
    partial_final_period_dates: Tuple[pd.Timestamp, ...] = ()
    source: Optional[str] = None
    notes: List[str] = field(default_factory=list)


def _normalize_historical_data(historical_data: Any) -> HistoricalReturns:
    if isinstance(historical_data, HistoricalReturns):
        return historical_data
    if isinstance(historical_data, pd.DataFrame):
        return HistoricalReturns(returns=historical_data, universe_metadata_supplied=False)
    raise ComparisonInputError(
        "historical_data must be a pandas DataFrame of returns or a HistoricalReturns "
        f"object; got {type(historical_data).__name__}.")


def _read(obj: Any, key: str) -> Any:
    """Read ``key`` from a dataclass/object attribute or from a mapping (to_dict())."""
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _plain_value(value: Any) -> Any:
    return value.value if isinstance(value, Enum) else value


@dataclass
class _PortfolioInput:
    """A solver result reduced to what the comparison needs (validated)."""

    label: str
    solver_name: Optional[str]
    asset_ids: List[Any]
    weights: np.ndarray            # effective weights: zero outside the selected support
    support: np.ndarray            # integer positions of the selected assets
    risk_aversion: Optional[float]
    max_unselected_leak: float
    solver_info: Dict[str, Any]
    solver_warnings: List[str]


_SOLVER_DIAGNOSTIC_KEYS = (
    "status", "optimality_proven", "feasible_solution_exists", "mip_gap", "best_bound",
    "solver_status_code", "solver_status_text", "solve_time_seconds", "nodes_processed",
    "n_selected", "objective_value",
)


def _extract_portfolio(obj: Any, label: str, config: ComparisonConfig,
                       fallback_asset_ids: Optional[Sequence[Any]]) -> _PortfolioInput:
    """
    Validate one solver ``PortfolioResult`` (object or dict) and extract weights.

    Why: the weight vector is meaningful only together with the asset identifiers
    it is indexed by. Everything the optimizer guarantees (sum to one, bounds,
    cardinality) is re-checked here only to the extent needed for a correct
    return calculation; the optimization itself is never repeated.
    """
    if obj is None:
        raise ComparisonInputError(f"{label}: portfolio result is None.")

    usable = _read(obj, "usable")
    if usable is None:
        raise ComparisonInputError(
            f"{label}: result has no 'usable' field; expected a solver PortfolioResult.")
    if not bool(usable):
        raise ComparisonInputError(
            f"{label}: solver result is not usable (status={_plain_value(_read(obj, 'status'))!r}). "
            f"Solver message: {_read(obj, 'error') or 'none'}. "
            "No comparison is produced from a failed or unvalidated portfolio.")

    raw_weights = _read(obj, "weights")
    if raw_weights is None:
        raise ComparisonInputError(f"{label}: result contains no weights.")
    weights = _as_float_vector(raw_weights, f"{label} weights")

    own_ids = _read(obj, "asset_ids")
    if own_ids is None:
        own_ids = fallback_asset_ids
    elif fallback_asset_ids is not None and list(own_ids) != list(fallback_asset_ids):
        raise ComparisonInputError(
            f"{label}: asset_ids stored in the result differ from the asset_ids supplied.")
    if own_ids is None:
        raise ComparisonInputError(
            f"{label}: no asset identifiers. PortfolioResult.asset_ids is None (the solver was "
            "called without asset_ids) and none were passed to compare_portfolios(asset_ids=...). "
            "Weights cannot be aligned to historical columns by position alone.")
    asset_ids = _validate_ids(own_ids, f"{label} asset_ids")
    if len(asset_ids) != weights.size:
        raise ComparisonInputError(
            f"{label}: {weights.size} weights but {len(asset_ids)} asset identifiers.")

    if float(weights.min()) < -config.weight_tolerance:
        raise ComparisonInputError(
            f"{label}: negative weight {float(weights.min()):.3e} (long-only expected).")

    selected_indices = _read(obj, "selected_indices")
    if selected_indices is not None:
        support = np.asarray(list(selected_indices), dtype=int)
        if support.size == 0 or len(set(support.tolist())) != support.size \
                or support.min() < 0 or support.max() >= weights.size:
            raise ComparisonInputError(f"{label}: invalid selected_indices.")
        support = np.sort(support)
        selected_ids = _read(obj, "selected_asset_ids")
        if selected_ids is not None and list(selected_ids) != [asset_ids[i] for i in support]:
            raise ComparisonInputError(
                f"{label}: selected_asset_ids are inconsistent with selected_indices/asset_ids.")
    else:
        support = np.flatnonzero(np.abs(weights) > config.unselected_weight_tolerance)
        if support.size == 0:
            raise ComparisonInputError(f"{label}: all weights are zero.")

    mask = np.zeros(weights.size, dtype=bool)
    mask[support] = True
    leak = float(np.max(np.abs(weights[~mask]))) if (~mask).any() else 0.0
    if leak > config.unselected_weight_tolerance:
        raise ComparisonInputError(
            f"{label}: an unselected asset carries weight {leak:.3e} "
            f"(> {config.unselected_weight_tolerance:g}).")
    effective = np.where(mask, weights, 0.0)
    if abs(float(effective.sum()) - 1.0) > config.weight_tolerance:
        raise ComparisonInputError(
            f"{label}: weights sum to {float(effective.sum()):.10f}, expected 1 "
            f"(tolerance {config.weight_tolerance:g}).")

    risk_aversion = _read(obj, "risk_aversion")
    solver_info = {key: _plain_value(_read(obj, key)) for key in _SOLVER_DIAGNOSTIC_KEYS}
    solver_warnings = [str(m) for m in (_read(obj, "warning_messages") or [])]
    return _PortfolioInput(
        label=label, solver_name=_read(obj, "portfolio_name"), asset_ids=asset_ids,
        weights=effective, support=support,
        risk_aversion=None if risk_aversion is None else float(risk_aversion),
        max_unselected_leak=leak, solver_info=solver_info, solver_warnings=solver_warnings)


def _as_float_vector(values: Any, name: str) -> np.ndarray:
    try:
        array = np.asarray(values)
        if array.dtype == bool or not (np.issubdtype(array.dtype, np.integer)
                                       or np.issubdtype(array.dtype, np.floating)):
            raise TypeError(f"unsupported dtype {array.dtype}")
        array = array.astype(float)
    except (TypeError, ValueError) as exc:
        raise ComparisonInputError(f"{name} must be numeric: {exc}") from exc
    if array.ndim != 1 or array.size == 0:
        raise ComparisonInputError(f"{name} must be a non-empty 1-D vector; got shape {array.shape}.")
    if not np.all(np.isfinite(array)):
        raise ComparisonInputError(f"{name} contains NaN or infinite values.")
    return array


def _validate_ids(ids: Any, name: str) -> List[Any]:
    if isinstance(ids, (str, bytes)):
        raise ComparisonInputError(f"{name} must be a sequence of identifiers, not one string.")
    try:
        id_list = list(ids)
        unique = len(set(id_list))
    except TypeError as exc:
        raise ComparisonInputError(f"{name} must be an iterable of hashable identifiers.") from exc
    if unique != len(id_list):
        raise ComparisonInputError(f"{name} contains duplicate identifiers.")
    return id_list


def _check_portfolio_pair(a: _PortfolioInput, b: _PortfolioInput) -> None:
    """Fair comparison: same universe/order and same risk aversion."""
    if a.asset_ids != b.asset_ids:
        raise ComparisonInputError(
            "Portfolio A and B are indexed by different asset identifiers (different universe "
            "or order). They must refer to exactly the same assets in the same order.")
    if a.risk_aversion is not None and b.risk_aversion is not None:
        if not math.isclose(a.risk_aversion, b.risk_aversion, rel_tol=1e-12, abs_tol=0.0):
            raise ComparisonInputError(
                f"Portfolio A and B used different risk aversion ({a.risk_aversion} vs "
                f"{b.risk_aversion}); the comparison would not be fair.")


# ============================================================
# 3. HISTORICAL DATA PREPARATION
# ============================================================

def load_returns_from_excel(path: Any, frequency: str = "monthly", *,
                            drop_partial_final_period: bool = False) -> HistoricalReturns:

    if frequency not in EXCEL_RETURN_SHEETS:
        raise ComparisonInputError(f"frequency must be one of {sorted(EXCEL_RETURN_SHEETS)}.")
    path = Path(path)
    if not path.exists():
        raise ComparisonInputError(f"Workbook not found: {path}")

    universe = pd.read_excel(path, sheet_name="Universe")
    missing_cols = {"ticker", "role"} - set(universe.columns)
    if missing_cols:
        raise ComparisonInputError(f"Universe sheet lacks columns {sorted(missing_cols)}.")
    role = universe["role"].astype(str).str.strip().str.lower()
    investable = universe.loc[role == "asset", "ticker"].astype(str).tolist()
    benchmarks = universe.loc[role == "benchmark", "ticker"].astype(str).tolist()
    if "data_source" in universe.columns:
        source_text = universe["data_source"].astype(str).str.strip().str.upper()
        synthetic = universe.loc[source_text.str.startswith("SYNTHETIC"), "ticker"].astype(str).tolist()
    else:
        synthetic = []

    frame = pd.read_excel(path, sheet_name=EXCEL_RETURN_SHEETS[frequency])
    frame = frame.set_index(frame.columns[0])
    frame.index = pd.DatetimeIndex(frame.index, name="date")
    absent = [t for t in investable if t not in frame.columns]
    if absent:
        raise ComparisonInputError(f"Universe assets missing from the returns sheet: {absent[:10]}")
    not_investable = [c for c in frame.columns if c not in set(investable)]
    frame = frame[investable]

    notes = [SURVIVORSHIP_NOTE]
    if not_investable:
        notes.append(f"Excluded non-investable columns: {not_investable}.")
    if synthetic:
        notes.append(f"Synthetic (simulated, not market) assets in the universe: {synthetic}.")

    partial_dates: Tuple[pd.Timestamp, ...] = ()
    if frequency == "monthly":
        daily_dates = pd.read_excel(path, sheet_name=EXCEL_RETURN_SHEETS["daily"], usecols=[0])
        last_trading_day = pd.DatetimeIndex(daily_dates.iloc[:, 0]).max()
        late = frame.index[frame.index > last_trading_day]
        if len(late):
            notes.append(
                f"Monthly row(s) {[d.date().isoformat() for d in late]} are dated after the last "
                f"daily trading date {last_trading_day.date().isoformat()}: the final month is "
                "incomplete.")
            if drop_partial_final_period:
                frame = frame.loc[frame.index <= last_trading_day]
            else:
                partial_dates = tuple(late)
    return HistoricalReturns(
        returns=frame, frequency=frequency, benchmark_tickers=tuple(benchmarks),
        synthetic_tickers=tuple(synthetic), universe_metadata_supplied=True,
        partial_final_period_dates=partial_dates, source=str(path), notes=notes)


def _prepare_returns(hist: HistoricalReturns, required_ids: Sequence[Any],
                     config: ComparisonConfig) -> Tuple[pd.DataFrame, pd.DatetimeIndex, List[str]]:
    """
    Validate the returns table and keep only the columns needed by A or B.

    Returns (required returns as float, full list of dates, warnings). Validation:
    valid / unique / ascending dates; consistent frequency; required columns
    present and numeric; no infinities; no return <= -100 %; units sanity.
    """
    warnings: List[str] = []
    frame = hist.returns
    if hist.frequency is not None and hist.frequency != config.frequency:
        raise ComparisonInputError(
            f"Historical data is {hist.frequency!r} but the config requests {config.frequency!r}; "
            "frequencies must not be mixed.")
    if frame.shape[0] == 0:
        raise ComparisonInputError("Historical returns table is empty.")
    if frame.columns.duplicated().any():
        dup = frame.columns[frame.columns.duplicated()].tolist()
        raise ComparisonInputError(f"Historical data has duplicate columns: {dup[:10]}")

    index = frame.index
    if pd.api.types.is_numeric_dtype(index) or pd.api.types.is_bool_dtype(index):
        raise ComparisonInputError(
            "Historical data index must contain dates, not numbers (a numeric index would be "
            "silently read as nanosecond timestamps).")
    try:
        dates = pd.DatetimeIndex(pd.to_datetime(index))
    except Exception as exc:
        raise ComparisonInputError(f"Historical data contains invalid dates: {exc}") from exc
    if dates.isna().any():
        raise ComparisonInputError("Historical data contains missing/invalid dates (NaT).")
    if dates.tz is not None:
        raise ComparisonInputError("Historical dates must be timezone-naive.")
    if dates.has_duplicates:
        dup = dates[dates.duplicated()].unique()[:5]
        raise ComparisonInputError(f"Historical data contains duplicate dates, e.g. {list(dup)}.")
    if not dates.is_monotonic_increasing:
        raise ComparisonInputError(
            "Historical dates are not in chronological order; refusing to compute returns, "
            "wealth or drawdowns on unordered observations.")
    _check_frequency(dates, config.frequency)

    missing = [t for t in required_ids if t not in frame.columns]
    if missing:
        raise ComparisonInputError(
            f"Historical data lacks {len(missing)} required asset column(s): {missing[:10]}")
    subset = frame.loc[:, list(required_ids)]
    bad_dtype = [c for c in subset.columns
                 if not pd.api.types.is_numeric_dtype(subset[c]) or pd.api.types.is_bool_dtype(subset[c])]
    if bad_dtype:
        raise ComparisonInputError(f"Non-numeric return columns: {bad_dtype[:10]}")
    values = subset.to_numpy(dtype=float)
    if np.isinf(values).any():
        raise ComparisonInputError("Historical returns contain infinite values.")
    if config.return_units == "percent":
        values = values / 100.0
    finite = np.isfinite(values)
    if np.any(values[finite] <= -1.0):
        raise ComparisonInputError(
            "Historical returns contain a value <= -100 %, impossible for a long-only simple return "
            "(check units).")
    if finite.any() and float(np.median(np.abs(values[finite]))) > PERCENT_UNITS_SUSPICION_LEVEL:
        warnings.append(
            "Median absolute return exceeds 0.5: the data may be in percent, not decimals. "
            "Verify return_units.")
    prepared = pd.DataFrame(values, index=dates, columns=list(required_ids))
    return prepared, dates, warnings


def _check_frequency(dates: pd.DatetimeIndex, frequency: str) -> None:
    """Reject data whose spacing contradicts the declared frequency (no mixing)."""
    if len(dates) < 2:
        return
    median_gap = float(pd.Series(dates).diff().dt.days.dropna().median())
    if frequency == "monthly":
        low, high = MONTHLY_MEDIAN_GAP_DAYS
        if not low <= median_gap <= high:
            raise ComparisonInputError(
                f"Frequency 'monthly' requested but the median spacing is {median_gap:g} days.")
    elif median_gap > DAILY_MAX_MEDIAN_GAP_DAYS:
        raise ComparisonInputError(
            f"Frequency 'daily' requested but the median spacing is {median_gap:g} days.")


# ============================================================
# 4. ASSET AND DATE ALIGNMENT
# ============================================================

def _select_evaluation_window(prepared: pd.DataFrame, all_dates: pd.DatetimeIndex,
                              config: ComparisonConfig) -> Tuple[pd.DataFrame, pd.Timestamp]:
    """
    Apply the inclusive [evaluation_start, evaluation_end] bounds.

    Also returns the START OF THE FIRST RETURN PERIOD: the observation date just
    before the first evaluated one. A return dated d covers (previous date, d], so
    that previous date is when the first position is actually taken; it is the
    quantity compared with the training cutoffs.
    """
    start = None if config.evaluation_start is None else _to_timestamp(
        config.evaluation_start, "evaluation_start")
    end = None if config.evaluation_end is None else _to_timestamp(
        config.evaluation_end, "evaluation_end")
    mask = np.ones(len(prepared), dtype=bool)
    if start is not None:
        mask &= prepared.index >= start
    if end is not None:
        mask &= prepared.index <= end
    window = prepared.loc[mask]
    if window.empty:
        raise ComparisonInputError(
            f"No observations between {start} and {end} "
            f"(data span {all_dates[0].date()} to {all_dates[-1].date()}).")
    first_position = int(all_dates.get_loc(window.index[0]))
    period_start = all_dates[first_position - 1] if first_position > 0 else window.index[0]
    return window, period_start


def _drop_incomplete_dates(window: pd.DataFrame) -> Tuple[pd.DataFrame, List[pd.Timestamp]]:
    """
    Missing-data policy: keep a date only if ALL required assets have a return.

    The union of A's and B's holdings is required, so A and B are always evaluated
    on exactly the same dates. Nothing is imputed (no zero-fill, no forward-fill).
    """
    complete = window.notna().all(axis=1)
    excluded = list(window.index[~complete.to_numpy()])
    retained = window.loc[complete.to_numpy()]
    if retained.empty:
        raise ComparisonInputError("No date has valid returns for every required asset.")
    return retained, excluded


# ============================================================
# 5. PORTFOLIO RETURN CONSTRUCTION
# ============================================================

def portfolio_return_series(returns: pd.DataFrame, weights_by_asset: Mapping[Any, float]) -> np.ndarray:
    """
    R_p,t = sum_i w_i R_i,t  for every date t (fixed target weights).

    ``weights_by_asset`` maps ticker -> weight; tickers of ``returns`` that are not
    in it get weight 0. Alignment is by name, never by position.
    """
    weights = pd.Series(weights_by_asset, dtype=float).reindex(returns.columns).fillna(0.0)
    return returns.to_numpy(dtype=float) @ weights.to_numpy(dtype=float)


# ============================================================
# 6. FINANCIAL PERFORMANCE METRICS
# ============================================================

def realized_return(portfolio_returns: np.ndarray) -> float:
    """
    Metric 1 -- cumulative compounded return: R_total = prod(1 + R_p,t) - 1.

    Decimal output (0.155 = 15.5 %). Periodic returns are NOT summed.
    """
    r = _returns_array(portfolio_returns)
    return float(np.prod(1.0 + r) - 1.0)


def realized_volatility(portfolio_returns: np.ndarray,
                        periods_per_year: Optional[int] = None) -> float:
    """
    Metric 2 -- sample standard deviation of periodic returns (ddof = 1):

        sigma = sqrt( sum (R_t - R_bar)^2 / (T - 1) )

    Periodic by default; if ``periods_per_year`` is given the result is multiplied
    by sqrt(periods_per_year). Needs T >= 2.
    """
    r = _returns_array(portfolio_returns)
    if r.size < 2:
        raise MetricUnavailableError("sample volatility needs at least 2 observations.")
    sigma = float(np.std(r, ddof=1))
    return sigma * math.sqrt(periods_per_year) if periods_per_year else sigma


def periodic_risk_free_rate(annual_rate: float, periods_per_year: int) -> float:
    """Per-period rate equivalent to an annual simple rate: (1 + rf)^(1/ppy) - 1."""
    return (1.0 + _validate_risk_free_rate(annual_rate)) ** (1.0 / periods_per_year) - 1.0


def sharpe_ratio(portfolio_returns: np.ndarray, risk_free_per_period: float = 0.0,
                 periods_per_year: Optional[int] = None) -> float:
    """
    Metric 3 -- Sharpe = mean(R_p - R_f) / std(R_p - R_f), std with ddof = 1.

    ``risk_free_per_period`` must be on the same frequency as the returns. With a
    constant R_f the denominator equals std(R_p). If ``periods_per_year`` is given
    the periodic ratio is multiplied by sqrt(periods_per_year). Undefined (raises
    MetricUnavailableError) for T < 2 or zero variance.
    """
    r = _returns_array(portfolio_returns)
    if r.size < 2:
        raise MetricUnavailableError("Sharpe ratio needs at least 2 observations.")
    excess = r - float(risk_free_per_period)
    sigma = float(np.std(excess, ddof=1))
    if sigma * sigma <= ZERO_VARIANCE_TOLERANCE:
        raise MetricUnavailableError("excess returns have zero variance; Sharpe is undefined.")
    ratio = float(np.mean(excess)) / sigma
    return ratio * math.sqrt(periods_per_year) if periods_per_year else ratio


# ============================================================
# 7. RISK METRICS
# ============================================================

def wealth_path(portfolio_returns: np.ndarray) -> np.ndarray:
    """Wealth V_0 = 1, V_t = V_{t-1}(1 + R_p,t). Length T + 1 (initial value included)."""
    r = _returns_array(portfolio_returns)
    return np.concatenate(([1.0], np.cumprod(1.0 + r)))


def drawdown_series(wealth: np.ndarray) -> np.ndarray:
    """DD_t = V_t / max(V_0..V_t) - 1 (<= 0). The initial value is part of the running peak."""
    wealth = np.asarray(wealth, dtype=float)
    return wealth / np.maximum.accumulate(wealth) - 1.0


def max_drawdown(portfolio_returns: np.ndarray) -> float:
    """
    Metric 4 -- MDD = min_t DD_t, a non-positive decimal (-0.20 = -20 %).

    Example: wealth 1 -> 1.2 -> 0.9 gives -25 %; a path that only falls from 1 has
    its peak at V_0 = 1.
    """
    return float(np.min(drawdown_series(wealth_path(portfolio_returns))))


def empirical_var_cvar(portfolio_returns: np.ndarray) -> Tuple[float, float, int]:
    """
    Historical-simulation VaR and CVaR at 95 % (negative-return convention).

        q       = np.quantile(R_p, 0.05, method='linear')
        VaR_95  = q
        CVaR_95 = mean{ R_p,t : R_p,t <= q }

    The tail is closed at q (ties included) and never empty, since the minimum
    return is always <= q. Returns (VaR_95, CVaR_95, number of tail observations).
    """
    r = _returns_array(portfolio_returns)
    q = float(np.quantile(r, TAIL_PROBABILITY, method="linear"))
    tail = r[r <= q]
    return q, float(np.mean(tail)), int(tail.size)


def value_at_risk(portfolio_returns: np.ndarray) -> float:
    """Metric 5 -- VaR 95 %: the 5th percentile of periodic returns (e.g. -0.058)."""
    return empirical_var_cvar(portfolio_returns)[0]


def conditional_value_at_risk(portfolio_returns: np.ndarray) -> float:
    """Metric 6 -- CVaR 95 % (expected shortfall): mean return over the 5 % tail (<= VaR)."""
    return empirical_var_cvar(portfolio_returns)[1]


def _returns_array(values: Any) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    if array.ndim != 1 or array.size == 0:
        raise ComparisonInputError("portfolio returns must be a non-empty 1-D array.")
    if not np.all(np.isfinite(array)):
        raise ComparisonInputError("portfolio returns contain NaN or infinite values.")
    if np.any(array <= -1.0):
        raise ComparisonInputError("a portfolio return <= -100 % makes wealth non-positive.")
    return array


def compute_metrics(portfolio_returns: np.ndarray, config: ComparisonConfig
                    ) -> Tuple[Dict[str, Optional[float]], Dict[str, str], Dict[str, Any]]:
    """
    Compute the six metrics. A metric that cannot be computed is None, with the
    reason in the second return value (never a fake number).
    """
    ppy = config.periods_per_year if config.annualize else None
    rf = periodic_risk_free_rate(config.risk_free_rate_annual, config.periods_per_year)
    r = _returns_array(portfolio_returns)
    metrics: Dict[str, Optional[float]] = {name: None for name in METRIC_NAMES}
    reasons: Dict[str, str] = {}
    diagnostics: Dict[str, Any] = {"tail_observation_count": None}

    def attempt(name: str, function) -> None:
        try:
            value = function()
        except MetricUnavailableError as exc:
            reasons[name] = str(exc)
            return
        if not math.isfinite(value):
            reasons[name] = "non-finite result."
        else:
            metrics[name] = float(value)

    attempt("realized_return", lambda: realized_return(r))
    attempt("realized_volatility", lambda: realized_volatility(r, ppy))
    attempt("sharpe_ratio", lambda: sharpe_ratio(r, rf, ppy))
    attempt("max_drawdown", lambda: max_drawdown(r))
    if r.size < config.min_tail_observations:
        reason = (f"{r.size} observations < min_tail_observations={config.min_tail_observations}: "
                  "a 5 % tail is not estimable.")
        reasons["var_95"] = reasons["cvar_95"] = reason
    else:
        var_value, cvar_value, tail_count = empirical_var_cvar(r)
        diagnostics["tail_observation_count"] = tail_count
        attempt("var_95", lambda: var_value)
        attempt("cvar_95", lambda: cvar_value)
    return metrics, reasons, diagnostics


# ============================================================
# 8. PORTFOLIO COMPARISON
# ============================================================

def assess_out_of_sample(config: ComparisonConfig, first_period_start: pd.Timestamp
                         ) -> Tuple[bool, List[str]]:
    """
    Decide whether the evaluation is verifiably out-of-sample.

    Verified only if ALL of training_end_stat, training_end_ml and
    training_end_covariance are supplied and the first evaluated return period
    starts on/after max(stat, ml + embargo, covariance). Otherwise False, with
    warnings. Cutoffs are never inferred or defaulted.
    """
    cutoffs = {"mu_stat": config.training_end_stat, "mu_ml": config.training_end_ml,
               "covariance": config.training_end_covariance}
    missing = [name for name, value in cutoffs.items() if value is None]
    if missing:
        return False, [
            "OUT-OF-SAMPLE NOT VERIFIED: training cutoff(s) not established for "
            f"{', '.join(missing)}. These results must NOT be reported as out-of-sample "
            "performance; they may contain look-ahead bias."]
    effective = {
        "mu_stat": _to_timestamp(config.training_end_stat, "training_end_stat"),
        "mu_ml": _to_timestamp(config.training_end_ml, "training_end_ml")
                 + timedelta(days=config.ml_label_embargo_days),
        "covariance": _to_timestamp(config.training_end_covariance, "training_end_covariance"),
    }
    binding = max(effective, key=lambda k: effective[k])
    latest = effective[binding]
    if first_period_start >= latest:
        return True, []
    return False, [
        f"OUT-OF-SAMPLE NOT VERIFIED: the first evaluated return period starts "
        f"{first_period_start.date()}, before the latest effective training end "
        f"{latest.date()} ({binding}"
        f"{', incl. ' + str(config.ml_label_embargo_days) + '-day label embargo' if binding == 'mu_ml' else ''}). "
        "Part of the evaluation window overlaps the data used to build the portfolios: "
        "results are in-sample."]


def _compare_metrics(metrics_a: Mapping[str, Optional[float]], metrics_b: Mapping[str, Optional[float]]
                     ) -> Tuple[Dict[str, Optional[float]], Dict[str, Optional[str]]]:
    """Difference = A - B per metric, and which portfolio it favours (direction-aware)."""
    differences: Dict[str, Optional[float]] = {}
    favours: Dict[str, Optional[str]] = {}
    for name in METRIC_NAMES:
        a, b = metrics_a[name], metrics_b[name]
        if a is None or b is None:
            differences[name], favours[name] = None, None
            continue
        diff = a - b
        differences[name] = diff
        if abs(diff) <= TIE_TOLERANCE:
            favours[name] = "tie"
        else:
            a_is_better = diff > 0 if HIGHER_IS_BETTER[name] else diff < 0
            favours[name] = "A" if a_is_better else "B"
    return differences, favours


# ============================================================
# 9. RESULT STRUCTURING AND SERIALIZATION
# ============================================================

@dataclass
class PortfolioPerformance:
    """Realized performance of one portfolio (the six metrics + supporting data)."""

    key: str
    name: str
    solver_portfolio_name: Optional[str]
    metrics: Dict[str, Optional[float]]
    unavailable_metrics: Dict[str, str]
    allocation: Dict[str, Any]
    solver: Dict[str, Any]
    diagnostics: Dict[str, Any]
    series: Optional[Dict[str, Any]] = None


@dataclass
class PerformanceComparison:
    """
    Output of ``compare_portfolios``. (Named differently from solver.py's
    ``ComparisonResult`` on purpose, to avoid any clash between the two modules.)
    """

    portfolio_a: PortfolioPerformance
    portfolio_b: PortfolioPerformance
    differences: Dict[str, Optional[float]]
    favours: Dict[str, Optional[str]]
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """JSON-friendly dictionary (NaN/inf -> None, NumPy/pandas types converted)."""
        def portfolio(p: PortfolioPerformance) -> Dict[str, Any]:
            body = {
                "name": p.name, "solver_portfolio_name": p.solver_portfolio_name,
                "metrics": p.metrics, "unavailable_metrics": p.unavailable_metrics,
                "allocation": p.allocation, "solver": p.solver, "diagnostics": p.diagnostics}
            if p.series is not None:
                body["series"] = p.series
            return body

        return _to_plain({
            "portfolio_a": portfolio(self.portfolio_a),
            "portfolio_b": portfolio(self.portfolio_b),
            "comparison": {
                "convention": "difference = Portfolio A - Portfolio B",
                "differences": self.differences,
                "favours": self.favours,
                "interpretation": METRIC_INTERPRETATION,
            },
            "metadata": self.metadata,
        })

    def to_json(self, **kwargs: Any) -> str:
        """Strict JSON (``allow_nan=False``): no NaN/Infinity can leak into the output."""
        return json.dumps(self.to_dict(), allow_nan=False, **kwargs)


def _to_plain(obj: Any) -> Any:
    """Recursively convert to JSON-compatible values; non-finite floats become None."""
    if isinstance(obj, Enum):                  # before str: solver statuses are str-Enums
        return _to_plain(obj.value)
    if obj is None or isinstance(obj, (bool, str)):
        return obj
    if isinstance(obj, Mapping):
        return {str(k): _to_plain(v) for k, v in obj.items()}
    if isinstance(obj, np.ndarray):
        return [_to_plain(v) for v in obj.tolist()]
    if isinstance(obj, np.generic):
        return _to_plain(obj.item())
    if isinstance(obj, (pd.Timestamp,)):
        if pd.isna(obj):
            return None
        return obj.date().isoformat() if obj == obj.normalize() else obj.isoformat()
    if obj is pd.NaT:
        return None
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, (int,)):
        return obj
    if isinstance(obj, (list, tuple, set, frozenset)):
        items = sorted(obj, key=str) if isinstance(obj, (set, frozenset)) else obj
        return [_to_plain(v) for v in items]
    if isinstance(obj, Path):
        return str(obj)
    return str(obj)


def _build_portfolio_performance(key: str, name: str, item: _PortfolioInput,
                                 returns: np.ndarray, dates: pd.DatetimeIndex,
                                 config: ComparisonConfig) -> PortfolioPerformance:
    metrics, reasons, diagnostics = compute_metrics(returns, config)
    allocation = {
        "universe_size": len(item.asset_ids),
        "n_selected": int(item.support.size),
        "selected_asset_ids": [item.asset_ids[i] for i in item.support],
        "selected_weights": [float(item.weights[i]) for i in item.support],
        "weight_sum": float(item.weights.sum()),
        "max_unselected_weight_ignored": item.max_unselected_leak,
        "risk_aversion": item.risk_aversion,
    }
    series = None
    if config.include_series:
        wealth = wealth_path(returns)
        series = {
            "dates": list(dates),
            "portfolio_returns": returns,
            "wealth": wealth[1:],
            "drawdown": drawdown_series(wealth)[1:],
            "initial_wealth": 1.0,
        }
    return PortfolioPerformance(
        key=key, name=name, solver_portfolio_name=item.solver_name, metrics=metrics,
        unavailable_metrics=reasons, allocation=allocation, solver=item.solver_info,
        diagnostics=diagnostics, series=series)


# ============================================================
# 10. PUBLIC API
# ============================================================

def compare_portfolios(portfolio_a: Any, portfolio_b: Any, historical_data: Any, *,
                       config: Optional[ComparisonConfig] = None,
                       asset_ids: Optional[Sequence[Any]] = None) -> PerformanceComparison:
    """
    Compare Portfolio A (statistical) and B (ML) on realized historical data.

    Parameters
    ----------
    portfolio_a, portfolio_b : ``solver.PortfolioResult`` objects (or their
        ``to_dict()`` dictionaries), e.g. ``solver_result.portfolio_a``. Both must
        be ``usable``; otherwise ComparisonInputError is raised.
    historical_data : ``HistoricalReturns`` (see ``load_returns_from_excel``) or a
        DataFrame of decimal returns (DatetimeIndex, ticker columns).
    config : ``ComparisonConfig`` (default: monthly, annualized vol/Sharpe,
        0 % annual risk-free rate, no evaluation bounds, no training cutoffs).
    asset_ids : identifiers of the weight vectors; only needed if the results
        do not carry ``asset_ids`` themselves.

    Returns
    -------
    PerformanceComparison; ``.to_dict()`` / ``.to_json()`` give the dashboard structure.
    """
    return _run_comparison(portfolio_a, portfolio_b, historical_data,
                           config or ComparisonConfig(), asset_ids, [])


def compare_from_solver_result(solver_result: Any, historical_data: Any, *,
                               config: Optional[ComparisonConfig] = None,
                               asset_ids: Optional[Sequence[Any]] = None) -> PerformanceComparison:
    """
    Convenience wrapper for the object returned by ``solver.solve_both_portfolios``.

    Raises ComparisonInputError unless ``comparison_complete`` is True, then
    forwards ``portfolio_a`` / ``portfolio_b`` and the solver's warnings.
    """
    complete = _read(solver_result, "comparison_complete")
    if complete is None:
        raise ComparisonInputError(
            "solver_result has no 'comparison_complete' field; expected solver.ComparisonResult.")
    if not bool(complete):
        errors = _read(solver_result, "error_messages") or []
        raise ComparisonInputError(
            "Solver comparison is not complete "
            f"(status={_plain_value(_read(solver_result, 'status'))!r}): {' | '.join(map(str, errors))}")
    fallback_ids = asset_ids if asset_ids is not None else _read(solver_result, "asset_ids")
    extra = [f"[solver] {m}" for m in (_read(solver_result, "warning_messages") or [])]
    return _run_comparison(_read(solver_result, "portfolio_a"), _read(solver_result, "portfolio_b"),
                           historical_data, config or ComparisonConfig(), fallback_ids, extra)


def _run_comparison(portfolio_a: Any, portfolio_b: Any, historical_data: Any,
                    config: ComparisonConfig, asset_ids: Optional[Sequence[Any]],
                    extra_warnings: List[str]) -> PerformanceComparison:
    """Shared orchestration: extract -> align -> window -> returns -> metrics -> compare."""
    fallback_ids = None if asset_ids is None else _validate_ids(asset_ids, "asset_ids")
    item_a = _extract_portfolio(portfolio_a, "Portfolio A", config, fallback_ids)
    item_b = _extract_portfolio(portfolio_b, "Portfolio B", config, fallback_ids)
    _check_portfolio_pair(item_a, item_b)

    hist = _normalize_historical_data(historical_data)
    benchmark_names = set(config.benchmark_tickers) | set(hist.benchmark_tickers)

    # Assets actually needed: union of the two supports, kept in universe order.
    needed_positions = sorted(set(item_a.support.tolist()) | set(item_b.support.tolist()))
    required_ids = [item_a.asset_ids[i] for i in needed_positions]
    held_benchmarks = [t for t in required_ids if t in benchmark_names]
    if held_benchmarks:
        raise ComparisonInputError(
            f"Benchmark ticker(s) {held_benchmarks} are not investable but appear in a portfolio.")

    prepared, all_dates, data_warnings = _prepare_returns(hist, required_ids, config)
    window, first_period_start = _select_evaluation_window(prepared, all_dates, config)
    retained, excluded = _drop_incomplete_dates(window)

    weights_a = {item_a.asset_ids[i]: item_a.weights[i] for i in needed_positions}
    weights_b = {item_b.asset_ids[i]: item_b.weights[i] for i in needed_positions}
    returns_a = portfolio_return_series(retained, weights_a)   # same `retained` for A and B
    returns_b = portfolio_return_series(retained, weights_b)

    perf_a = _build_portfolio_performance("portfolio_a", PORTFOLIO_A_DISPLAY_NAME, item_a,
                                          returns_a, retained.index, config)
    perf_b = _build_portfolio_performance("portfolio_b", PORTFOLIO_B_DISPLAY_NAME, item_b,
                                          returns_b, retained.index, config)
    differences, favours = _compare_metrics(perf_a.metrics, perf_b.metrics)

    verified, oos_warnings = assess_out_of_sample(config, first_period_start)

    warnings: List[str] = list(data_warnings) + oos_warnings
    if not hist.universe_metadata_supplied:
        warnings.append("No universe metadata supplied: cannot verify whether selected assets are "
                        "synthetic or benchmarks.")
    synthetic_selected: Dict[str, List[Any]] = {}
    for item in (item_a, item_b):
        used = [item.asset_ids[i] for i in item.support if item.asset_ids[i] in set(hist.synthetic_tickers)]
        synthetic_selected[item.label] = used
        if used:
            warnings.append(f"{item.label} holds SYNTHETIC (simulated) asset(s) {used}: part of its "
                            "realized performance is not real market data.")
    partial_used = [d for d in hist.partial_final_period_dates if d in set(retained.index)]
    if partial_used:
        warnings.append(f"Evaluation includes incomplete period(s) {[d.date().isoformat() for d in partial_used]} "
                        "(label later than the last trading day).")
    if excluded:
        warnings.append(f"{len(excluded)} date(s) excluded for missing returns; the compounded series "
                        "skips them (not zero-filled).")
    for perf in (perf_a, perf_b):
        count = perf.diagnostics.get("tail_observation_count")
        if count is not None and count < NOISY_TAIL_OBSERVATIONS:
            warnings.append(f"{perf.key}: VaR/CVaR rest on only {count} tail observation(s); noisy.")
    for item in (item_a, item_b):
        warnings += [f"[{item.label}] {m}" for m in item.solver_warnings]
    warnings += extra_warnings
    warnings = list(dict.fromkeys(warnings))   # de-duplicate, keep order

    rf_periodic = periodic_risk_free_rate(config.risk_free_rate_annual, config.periods_per_year)
    metadata = {
        "evaluation_start": retained.index[0],
        "evaluation_end": retained.index[-1],
        "first_period_start": first_period_start,
        "frequency": config.frequency,
        "observation_count": int(len(retained)),
        "asset_count": len(required_ids),
        "universe_size": len(item_a.asset_ids),
        "rebalancing_method": REBALANCING_DESCRIPTION[config.frequency],
        "risk_free_rate": {
            "annual": config.risk_free_rate_annual,
            "per_period": rf_periodic,
            "convention": "per-period = (1 + annual)^(1/periods_per_year) - 1; constant over the window",
            "source": ("explicit simplifying assumption (no risk-free series in the dataset)"
                       if config.risk_free_rate_annual == 0.0 else "user-supplied"),
        },
        "annualization": {
            "applied": config.annualize,
            "periods_per_year": config.periods_per_year,
            "factor": math.sqrt(config.periods_per_year) if config.annualize else 1.0,
            "applies_to": ["realized_volatility", "sharpe_ratio"] if config.annualize else [],
            "not_annualized": ["realized_return (cumulative over the window)", "max_drawdown",
                               "var_95 (per-period)", "cvar_95 (per-period)"],
        },
        "risk_measure_convention": ("VaR/CVaR 95 %: historical simulation on per-period returns, "
                                    "negative-return convention, 5th percentile by linear "
                                    "interpolation, CVaR = mean of returns <= VaR."),
        "out_of_sample_verified": verified,
        "training_cutoffs": {
            "mu_stat": config.training_end_stat, "mu_ml": config.training_end_ml,
            "covariance": config.training_end_covariance,
            "ml_label_embargo_days": config.ml_label_embargo_days,
        },
        "data_validation": {
            "observations_in_window_before_filtering": int(len(window)),
            "observations_retained": int(len(retained)),
            "observations_in_dataset": int(len(all_dates)),
            "excluded_dates": excluded[:MAX_LISTED_EXCLUDED_DATES],
            "excluded_date_count": len(excluded),
            "dataset_span": [all_dates[0], all_dates[-1]],
            "return_units": config.return_units,
            "source": hist.source,
        },
        "synthetic_assets_selected": synthetic_selected,
        "data_notes": list(hist.notes),
        "same_dates_for_both_portfolios": True,
        "warnings": warnings,
    }
    return PerformanceComparison(perf_a, perf_b, differences, favours, metadata)