

# =============================================================================
# 1. IMPORTS
# =============================================================================
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

log = logging.getLogger("ml_expected_returns")


# =============================================================================
# 2. CONFIGURATION AND CONSTANTS
# =============================================================================
MODULE_VERSION = "1.0.0"
RETURN_UNIT = "decimal simple return"

PRICE_SHEET = "Prices_Daily"
UNIVERSE_SHEET = "Universe"
FEATURE_SHEET = "Features_ML"  # only used for the optional consistency check

# Feature definitions are those of the dataset's Features_ML sheet (verified
# identical to a recomputation from Prices_Daily).  The three price-LEVEL
# features (ma_5, ma_20, momentum_20d) are divided by P(t) so they are
# comparable across tickers (as recommended in the dataset's own notes).
BASE_FEATURES: Tuple[str, ...] = (
    "return_1d", "return_5d", "return_20d", "volatility_20d",
    "ma5_ratio",      # ma_5 / P(t) - 1
    "ma20_ratio",     # ma_20 / P(t) - 1
    "mom20_ratio",    # (P(t) - P(t-20)) / P(t)
)
HORIZON_COL = "horizon_days"
CATEGORICAL_FEATURES: Tuple[str, ...] = ("sector",)
MODEL_INPUT_COLUMNS: Tuple[str, ...] = BASE_FEATURES + (HORIZON_COL,) + CATEGORICAL_FEATURES
FEATURE_LOOKBACK = 20  # longest feature window (trading days)


@dataclass(frozen=True)
class MLConfig:
    """All tunable settings in one immutable object (hashed into the cache key)."""
    # Horizons used to build training examples (trading days).
    train_horizons: Tuple[int, ...] = (10, 20, 30, 40, 60, 80, 100, 120)
    # Horizons NEVER used as training examples; evaluated to test interpolation.
    interp_horizons: Tuple[int, ...] = (15, 25, 50, 70, 90, 110)
    # Training dates are subsampled every `train_date_stride` trading days
    # (= the smallest horizon, which removes near-duplicate rows) ...
    train_date_stride: int = 10
    # ... and evaluation dates every `eval_date_stride` trading days.
    eval_date_stride: int = 5
    val_frac: float = 0.15           # share of feature dates for validation
    test_frac: float = 0.15          # share of feature dates for the final test
    embargo_days: int = 5            # extra purge margin on top of label windows
    # Data-sufficiency thresholds for declaring a horizon "supported".
    min_labelled_dates: int = 750        # labelled dates per ticker
    min_effective_periods: float = 25.0  # train dates / H  (independent windows)
    min_eval_dates: int = 60             # labelled dates in validation and test
    candidates: Tuple[str, ...] = ("ridge_interact", "rf_raw", "hgb_raw", "hgb_sqrt_h")
    exclude_synthetic_from_training: bool = True
    random_seed: int = 42
    max_plausible_abs_return: float = 2.0   # |mu| above this => unit/annualisation bug
    max_missing_price_fraction: float = 0.01
    stale_warning_days: int = 10
    model_version: str = MODULE_VERSION


class MLModuleError(Exception):
    """Base class of all errors raised by this module."""


class DataIntegrityError(MLModuleError):
    """The dataset is malformed or insufficient."""


class HorizonError(MLModuleError, ValueError):
    """The requested horizon is invalid or unsupported."""


class LeakageError(MLModuleError):
    """A chronological-separation / purging invariant is violated."""


class IntegrationError(MLModuleError):
    """The output cannot satisfy Team 5's contract (universe, date, units...)."""


# =============================================================================
# 3. DATASET INSPECTION
# =============================================================================
def inspect_dataset(dataset_path: str | Path) -> dict:
    """Inspect the workbook schema and data quality WITHOUT assuming a layout.

    Returns a dictionary (also printable with `print_inspection_report`).
    """
    path = Path(dataset_path)
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")
    xl = pd.ExcelFile(path, engine="openpyxl")
    info: dict = {"file": str(path), "sheets": {}}
    for sheet in xl.sheet_names:
        head = xl.parse(sheet, nrows=3)
        info["sheets"][sheet] = {"n_columns": int(head.shape[1]),
                                 "columns_head": [str(c) for c in head.columns[:14]]}
    ds = load_dataset(path, _skip_validation=True)
    P = ds.prices
    gaps = P.index.to_series().diff().dt.days.dropna()
    info.update({
        "date_column": "date (index of Prices_Daily)",
        "price_column": f"wide layout: one column per ticker in '{PRICE_SHEET}' "
                        "(README: Adj Close = split+dividend adjusted total-return prices)",
        "n_trading_days": int(len(P)),
        "date_min": str(P.index.min().date()), "date_max": str(P.index.max().date()),
        "frequency": f"daily trading days (median gap {gaps.median():.0f} d, max gap {gaps.max():.0f} d)",
        "n_unique_tickers_in_prices": int(P.shape[1]),
        "n_investable_assets_universe": int(len(ds.universe)),
        "benchmark_or_extra_columns": ds.extra_columns,
        "synthetic_tickers": [t for t in ds.universe.index if ds.universe.loc[t, "is_synthetic"]],
        "sector_counts": ds.universe["sector"].value_counts().to_dict(),
        "missing_price_cells": int(P.isna().sum().sum()),
        "duplicate_dates": int(P.index.duplicated().sum()),
        "non_positive_prices": int((P <= 0).sum().sum()),
        "categorical_features": list(CATEGORICAL_FEATURES),
        "numerical_features": list(BASE_FEATURES),
        "features_precomputed_in_workbook": FEATURE_SHEET in xl.sheet_names,
        "feature_handling": "Rebuilt from Prices_Daily with the sheet's exact formulas "
                            "(equality to Features_ML verified with --verify-features-sheet).",
        "sha256": ds.sha256,
    })
    return info


def print_inspection_report(info: dict) -> None:
    """Human-readable dump of `inspect_dataset` output."""
    print("=" * 78 + "\nDATASET INSPECTION\n" + "=" * 78)
    for k, v in info.items():
        if k == "sheets":
            for s, d in v.items():
                print(f"  sheet {s:<20} cols={d['n_columns']:>4}  head={d['columns_head'][:6]}")
        else:
            print(f"{k:<36}: {v}")


# =============================================================================
# 4. DATA LOADING
# =============================================================================
@dataclass
class Dataset:
    prices: pd.DataFrame      # DatetimeIndex (unique, ascending) x asset tickers
    universe: pd.DataFrame    # index=ticker; cols sector, role, data_source, is_synthetic
    extra_columns: List[str]  # price columns that are not investable assets (e.g. SPY)
    sha256: str
    path: Path


_DATASET_CACHE: Dict[tuple, Dataset] = {}


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_dataset(dataset_path: str | Path, *, _skip_validation: bool = False) -> Dataset:
    """Load Universe + Prices_Daily; build the investable-asset price matrix."""
    path = Path(dataset_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")
    st = path.stat()
    cache_key = (str(path), st.st_mtime_ns, st.st_size, _skip_validation)
    if cache_key in _DATASET_CACHE:
        return _DATASET_CACHE[cache_key]

    try:
        xl = pd.ExcelFile(path, engine="openpyxl")
    except Exception as exc:  # corrupt file, wrong format ...
        raise DataIntegrityError(f"Cannot open workbook {path}: {exc}") from exc
    missing_sheets = [s for s in (PRICE_SHEET, UNIVERSE_SHEET) if s not in xl.sheet_names]
    if missing_sheets:
        raise DataIntegrityError(f"Missing required sheet(s): {missing_sheets}. "
                                 f"Found: {xl.sheet_names}")
    raw_prices = xl.parse(PRICE_SHEET)
    raw_univ = xl.parse(UNIVERSE_SHEET)
    ds = build_dataset(raw_prices, raw_univ, sha256=_file_sha256(path), path=path,
                       validate=not _skip_validation)
    _DATASET_CACHE[cache_key] = ds
    return ds


def build_dataset(raw_prices: pd.DataFrame, raw_universe: pd.DataFrame, *,
                  sha256: str = "in-memory", path: Path = Path("."),
                  validate: bool = True, cfg: Optional[MLConfig] = None) -> Dataset:
    """Turn raw sheet DataFrames into a validated `Dataset` (no silent repairs)."""
    cfg = cfg or MLConfig()
    raw_prices = raw_prices.copy()
    raw_universe = raw_universe.copy()
    raw_prices.columns = [str(c).strip() for c in raw_prices.columns]
    raw_universe.columns = [str(c).strip() for c in raw_universe.columns]

    # ---- 5a. schema checks -------------------------------------------------
    if "date" not in raw_prices.columns:
        raise DataIntegrityError(f"'{PRICE_SHEET}' has no 'date' column. "
                                 f"Columns: {list(raw_prices.columns)[:10]}")
    need = [c for c in ("ticker", "sector", "role") if c not in raw_universe.columns]
    if need:
        raise DataIntegrityError(f"'{UNIVERSE_SHEET}' is missing column(s) {need}. "
                                 f"Columns: {list(raw_universe.columns)}")

    # ---- 5b. dates ---------------------------------------------------------
    dates = pd.to_datetime(raw_prices["date"], errors="coerce")
    n_bad = int(dates.isna().sum())
    if n_bad:
        bad = raw_prices.loc[dates.isna(), "date"].head(5).tolist()
        raise DataIntegrityError(f"{n_bad} invalid/unparseable date(s) in '{PRICE_SHEET}', e.g. {bad}")
    dup = dates[dates.duplicated()]
    if len(dup):
        raise DataIntegrityError(f"{len(dup)} duplicated date row(s) in '{PRICE_SHEET}' "
                                 f"(each ticker/date must be unique), e.g. {[str(d.date()) for d in dup.head(5)]}")
    px = raw_prices.drop(columns=["date"])
    px.index = pd.DatetimeIndex(dates, name="date")
    try:
        px = px.apply(pd.to_numeric, errors="raise").astype("float64")
    except (ValueError, TypeError) as exc:
        raise DataIntegrityError(f"Non-numeric value in price columns: {exc}") from exc
    if not px.index.is_monotonic_increasing:
        log.warning("Prices_Daily dates were not ascending; sorting chronologically.")
        px = px.sort_index()
    if px.columns.duplicated().any():
        raise DataIntegrityError(f"Duplicate ticker columns: {px.columns[px.columns.duplicated()].tolist()}")

    # ---- universe ------------------------------------------------------------
    raw_universe["ticker"] = raw_universe["ticker"].astype(str).str.strip()
    if raw_universe["ticker"].duplicated().any():
        raise DataIntegrityError("Duplicate tickers in Universe: "
                                 f"{raw_universe.loc[raw_universe['ticker'].duplicated(), 'ticker'].tolist()}")
    if "data_source" not in raw_universe.columns:
        raw_universe["data_source"] = "unknown"
    raw_universe["is_synthetic"] = raw_universe["data_source"].astype(str).str.upper().str.contains("SYNTH")
    assets = raw_universe[raw_universe["role"].astype(str).str.strip().str.lower() == "asset"]
    univ = assets.set_index("ticker")[["sector", "role", "data_source", "is_synthetic"]]
    if univ.empty:
        raise DataIntegrityError("No row with role == 'Asset' in Universe.")
    absent = [t for t in univ.index if t not in px.columns]
    if absent:
        raise DataIntegrityError(f"Universe assets without a price column: {absent}")
    extra = [c for c in px.columns if c not in univ.index]
    prices = px[list(univ.index)]
    if validate:
        validate_prices(prices, cfg)
    return Dataset(prices=prices, universe=univ, extra_columns=extra, sha256=sha256, path=path)


# =============================================================================
# 5. DATA VALIDATION
# =============================================================================
def validate_prices(prices: pd.DataFrame, cfg: MLConfig) -> None:
    """Hard integrity checks on the investable-asset price matrix."""
    vals = prices.to_numpy(float)
    if np.isinf(vals).any():
        bad = prices.columns[np.isinf(vals).any(axis=0)].tolist()
        raise DataIntegrityError(f"Infinite price values for tickers: {bad[:10]}")
    with np.errstate(invalid="ignore"):
        nonpos = (vals <= 0)
    if nonpos.any():
        bad = prices.columns[nonpos.any(axis=0)].tolist()
        raise DataIntegrityError(f"Non-positive prices for tickers: {bad[:10]}")
    if len(prices) < FEATURE_LOOKBACK + 60:
        raise DataIntegrityError(f"Insufficient history: only {len(prices)} trading days.")
    frac = prices.isna().mean()
    too_many = frac[frac > cfg.max_missing_price_fraction]
    if len(too_many):
        raise DataIntegrityError(
            f"Tickers with more than {cfg.max_missing_price_fraction:.0%} missing prices "
            f"(not filled, not guessed): {too_many.round(4).to_dict()}")
    n_na = int(prices.isna().sum().sum())
    if n_na:
        log.warning("%d missing price cell(s); affected feature/target rows are dropped, never filled.", n_na)


# =============================================================================
# 6. FEATURE PREPROCESSING  (causal feature construction)
# =============================================================================
def _shift_down(a: np.ndarray, k: int) -> np.ndarray:
    """out[t] = a[t-k] (NaN for t<k): only PAST values."""
    out = np.full_like(a, np.nan, dtype=float)
    out[k:] = a[:-k]
    return out


def compute_wide_features(prices: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Features_ML formulas on the full (dates x tickers) matrix.

    Every feature at row t uses prices at rows <= t only.
    """
    P = prices.to_numpy(float)
    r1 = P / _shift_down(P, 1) - 1.0
    out = {
        "return_1d": r1,
        "return_5d": P / _shift_down(P, 5) - 1.0,
        "return_20d": P / _shift_down(P, 20) - 1.0,
        "volatility_20d": pd.DataFrame(r1).rolling(20).std().to_numpy(),
        "ma_5": pd.DataFrame(P).rolling(5).mean().to_numpy(),
        "ma_20": pd.DataFrame(P).rolling(20).mean().to_numpy(),
        "momentum_20d": P - _shift_down(P, 20),
    }
    out["ma5_ratio"] = out["ma_5"] / P - 1.0
    out["ma20_ratio"] = out["ma_20"] / P - 1.0
    out["mom20_ratio"] = out["momentum_20d"] / P
    return out


def build_feature_panel(prices: pd.DataFrame, universe: pd.DataFrame) -> pd.DataFrame:
    """Long panel (one row per valid ticker/date) with the model's features.

    Columns: pos (row position in the trading calendar), tidx (ticker index),
    ticker, sector, date, BASE_FEATURES.  Rows with any non-finite feature are
    dropped (never imputed here).
    """
    n, t = prices.shape
    wide = compute_wide_features(prices)
    tickers = np.array(prices.columns, dtype=object)
    sectors = universe.loc[prices.columns, "sector"].astype(str).to_numpy(dtype=object)
    pos = np.repeat(np.arange(n, dtype=np.int32), t)
    tidx = np.tile(np.arange(t, dtype=np.int32), n)
    data = {"pos": pos, "tidx": tidx, "ticker": tickers[tidx], "sector": sectors[tidx]}
    for f in BASE_FEATURES:
        data[f] = wide[f].ravel()
    panel = pd.DataFrame(data)
    finite = np.isfinite(panel[list(BASE_FEATURES)].to_numpy()).all(axis=1)
    panel = panel.loc[finite].reset_index(drop=True)
    panel["date"] = prices.index.to_numpy()[panel["pos"].to_numpy()]
    return panel


def verify_features_against_sheet(dataset_path: str | Path) -> pd.DataFrame:
    """OPTIONAL (slow, ~1 min): compare recomputed features with the Features_ML sheet."""
    ds = load_dataset(dataset_path)
    sheet = pd.read_excel(dataset_path, sheet_name=FEATURE_SHEET, engine="openpyxl")
    wide = compute_wide_features(ds.prices)
    rows = []
    for col in ("return_1d", "return_5d", "return_20d", "volatility_20d", "ma_5", "ma_20", "momentum_20d"):
        long = pd.DataFrame(wide[col], index=ds.prices.index, columns=ds.prices.columns)
        long = long.reset_index().melt(id_vars="date", var_name="ticker", value_name=col + "_re")
        m = sheet[["date", "ticker", col]].merge(long, on=["date", "ticker"], how="left")
        rows.append({"feature": col, "rows_compared": int(len(m)),
                     "max_abs_diff": float(np.nanmax(np.abs(m[col] - m[col + "_re"]))),
                     "rows_not_matched": int(m[col + "_re"].isna().sum())})
    return pd.DataFrame(rows)


# =============================================================================
# 7. HORIZON-SPECIFIC TARGET GENERATION
# =============================================================================
def validate_horizon_value(horizon_days: object) -> int:
    """H must be a positive INTEGER (bool / float / str are rejected)."""
    if isinstance(horizon_days, (bool, np.bool_)) or not isinstance(horizon_days, (int, np.integer)):
        raise HorizonError(f"horizon_days must be a positive integer number of trading days; "
                           f"got {horizon_days!r} ({type(horizon_days).__name__}).")
    h = int(horizon_days)
    if h <= 0:
        raise HorizonError(f"horizon_days must be positive; got {h}.")
    return h


def compute_horizon_target_matrix(price_values: np.ndarray, h: int) -> np.ndarray:
    """R_{i,t,H} = (P_{i,t+H} - P_{i,t}) / P_{i,t}, column-wise (same ticker only).

    Rows t > N-1-H have no future price -> NaN (never fabricated).
    """
    n = price_values.shape[0]
    out = np.full(price_values.shape, np.nan, dtype=float)
    if h < n:
        out[: n - h] = price_values[h:] / price_values[: n - h] - 1.0
    return out


# =============================================================================
# 8. MULTI-HORIZON TRAINING DATASET CONSTRUCTION
# =============================================================================
def build_multihorizon_examples(panel: pd.DataFrame, price_values: np.ndarray,
                                horizons: Sequence[int]) -> pd.DataFrame:
    """Stack (ticker, date, features, horizon, target) rows for every horizon.

    Only rows whose label exists (pos + H <= last row) are kept.  Each row
    carries `target_end_pos = pos + H` (the label window end) for purging.
    """
    if panel.empty:
        return panel.assign(**{HORIZON_COL: pd.Series(dtype="int32"),
                               "target": pd.Series(dtype="float64"),
                               "target_end_pos": pd.Series(dtype="int32")})
    frames = []
    pos = panel["pos"].to_numpy()
    tidx = panel["tidx"].to_numpy()
    for h in sorted(set(int(x) for x in horizons)):
        T = compute_horizon_target_matrix(price_values, h)
        y = T[pos, tidx]
        keep = np.flatnonzero(np.isfinite(y))
        f = panel.iloc[keep].copy()
        f[HORIZON_COL] = np.int32(h)
        f["target"] = y[keep]
        f["target_end_pos"] = (f["pos"].to_numpy() + h).astype(np.int32)
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


# =============================================================================
# 9. CHRONOLOGICAL PURGING AND SPLITTING
# =============================================================================
@dataclass(frozen=True)
class SplitPlan:
    """Boundaries in row positions of the trading calendar."""
    first_pos: int       # first feature date
    val_start: int
    test_start: int
    last_pos: int        # last price row
    embargo: int


def make_split_plan(feature_positions: np.ndarray, n_prices: int, cfg: MLConfig) -> SplitPlan:
    fp = np.unique(feature_positions)
    n = len(fp)
    if n < 200:
        raise DataIntegrityError(f"Only {n} feature dates available: too few for train/val/test.")
    val_start = int(fp[int(n * (1.0 - cfg.val_frac - cfg.test_frac))])
    test_start = int(fp[int(n * (1.0 - cfg.test_frac))])
    return SplitPlan(int(fp[0]), val_start, test_start, int(n_prices - 1), cfg.embargo_days)


def on_grid(pos: np.ndarray, anchor: int, stride: int) -> np.ndarray:
    """Boolean mask of positions lying on the stride grid anchored at `anchor`."""
    return ((pos - anchor) % stride) == 0


def purged_train_mask(ex: pd.DataFrame, boundary: int, embargo: int) -> np.ndarray:
    """Training rows allowed before `boundary`: feature date AND label end strictly
    before the boundary (minus embargo).  Based on the actual label end date."""
    return ((ex["pos"].to_numpy() < boundary) &
            (ex["target_end_pos"].to_numpy() + embargo < boundary))


def eval_window_mask(ex: pd.DataFrame, start: int, end_excl: int, right_embargo: int) -> np.ndarray:
    """Evaluation rows in [start, end_excl) whose labels also end before the next
    period (so validation labels never touch test-period prices)."""
    p = ex["pos"].to_numpy()
    e = ex["target_end_pos"].to_numpy()
    return (p >= start) & (p < end_excl) & (e + right_embargo < end_excl)


def assert_chronological_separation(train: pd.DataFrame, evaluation: pd.DataFrame,
                                    embargo: int, name: str = "evaluation") -> None:
    """Hard runtime guard: raises LeakageError if train labels overlap the eval period."""
    if train.empty or evaluation.empty:
        raise LeakageError(f"Empty train or {name} set after purging.")
    eval_start = int(evaluation["pos"].min())
    if int(train["pos"].max()) >= eval_start:
        raise LeakageError(f"Training feature dates reach the {name} period.")
    if int(train["target_end_pos"].max()) + embargo >= eval_start:
        raise LeakageError(f"Training label windows overlap the {name} period "
                           f"(max label end {int(train['target_end_pos'].max())} "
                           f"+ embargo {embargo} >= start {eval_start}).")


def historical_mean_baseline(price_values: np.ndarray, train_positions: np.ndarray,
                             tidx: np.ndarray, horizons: Sequence[int],
                             boundary: int, embargo: int) -> Dict[int, float]:
    """Per-horizon historical-mean baseline: mean H-day return over the PURGED
    training window (labels known before `boundary`).  Defined for every H,
    including interpolation horizons that are never trained on."""
    out: Dict[int, float] = {}
    for h in sorted(set(int(x) for x in horizons)):
        ok = train_positions[(train_positions + h + embargo) < boundary]
        T = compute_horizon_target_matrix(price_values, h)[np.ix_(ok, tidx)]
        T = T[np.isfinite(T)]
        if T.size == 0:
            raise DataIntegrityError(f"No training labels available for baseline at H={h}.")
        out[h] = float(T.mean())
    return out


def compute_horizon_support(fp: np.ndarray, n_prices: int, plan: SplitPlan,
                            cfg: MLConfig, horizons: Sequence[int]) -> pd.DataFrame:
    """Data-sufficiency table per horizon + contiguous supported range flag."""
    rows = []
    last = n_prices - 1
    for h in sorted(set(int(x) for x in horizons)):
        n_lab = int((fp + h <= last).sum())
        n_tr = int(((fp < plan.val_start) & (fp + h + cfg.embargo_days < plan.val_start)).sum())
        n_va = int(((fp >= plan.val_start) & (fp < plan.test_start) &
                    (fp + h + cfg.embargo_days < plan.test_start)).sum())
        n_te = int(((fp >= plan.test_start) & (fp + h <= last)).sum())
        eff = n_tr / h
        why = []
        if n_lab < cfg.min_labelled_dates:
            why.append(f"labelled dates {n_lab} < {cfg.min_labelled_dates}")
        if eff < cfg.min_effective_periods:
            why.append(f"effective independent train periods {eff:.1f} < {cfg.min_effective_periods}")
        if n_va < cfg.min_eval_dates:
            why.append(f"validation dates {n_va} < {cfg.min_eval_dates}")
        if n_te < cfg.min_eval_dates:
            why.append(f"test dates {n_te} < {cfg.min_eval_dates}")
        rows.append({"horizon_trading_days": h, "labelled_dates_per_ticker": n_lab,
                     "train_dates_after_purge": n_tr, "effective_train_periods": round(eff, 2),
                     "validation_dates_after_purge": n_va, "test_dates": n_te,
                     "sufficient_data": not why, "reason": "; ".join(why)})
    tbl = pd.DataFrame(rows)
    ok = True
    flags = []
    for s in tbl["sufficient_data"]:
        ok = ok and bool(s)
        flags.append(ok)
    tbl["in_supported_range"] = flags
    return tbl


def supported_range_from_table(tbl: pd.DataFrame) -> Tuple[int, int]:
    good = tbl.loc[tbl["in_supported_range"], "horizon_trading_days"]
    if good.empty:
        reasons = tbl[["horizon_trading_days", "reason"]].to_dict("records")
        raise HorizonError(f"No horizon has sufficient data. Reasons: {reasons}")
    return int(good.min()), int(good.max())


# =============================================================================
# 10. PREPROCESSING PIPELINE  (fitted on training rows only, inside the model)
# =============================================================================
class HorizonInteractions(BaseEstimator, TransformerMixin):
    """Appends (numeric feature x horizon) products so a LINEAR model can learn
    horizon-dependent coefficients.  Expects scaled numeric columns first with
    horizon_days as the LAST numeric column."""

    def __init__(self, n_numeric: int = 0):
        self.n_numeric = n_numeric

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=float)
        base = X[:, : self.n_numeric - 1]
        h = X[:, self.n_numeric - 1: self.n_numeric]
        return np.hstack([X, base * h])


def build_preprocessor(scale: bool) -> ColumnTransformer:
    num_cols = list(BASE_FEATURES) + [HORIZON_COL]
    num_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        num_steps.append(("scale", StandardScaler()))
    cat_steps = [("impute", SimpleImputer(strategy="most_frequent")),
                 ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]
    return ColumnTransformer(
        [("num", Pipeline(num_steps), num_cols),
         ("cat", Pipeline(cat_steps), list(CATEGORICAL_FEATURES))],
        sparse_threshold=0.0, verbose_feature_names_out=False)


# =============================================================================
# 11. MODEL CONSTRUCTION
# =============================================================================
@dataclass(frozen=True)
class ModelSpec:
    name: str
    family: str            # ridge | rf | hgb
    params: dict
    target_power: float    # fit y / H**power, predict back x H**power (0 = raw target)
    description: str


def default_model_specs(seed: int) -> Dict[str, ModelSpec]:
    return {
        "ridge_interact": ModelSpec(
            "ridge_interact", "ridge", {"alpha": 100.0}, 0.0,
            "Ridge on standardised features + horizon + feature x horizon interactions"),
        "rf_raw": ModelSpec(
            "rf_raw", "rf",
            {"n_estimators": 50, "max_depth": 8, "min_samples_leaf": 500, "max_features": 0.5,
             "max_samples": 0.15, "n_jobs": -1, "random_state": seed}, 0.0,
            "Random Forest, raw cumulative-return target, horizon as feature"),
        "hgb_raw": ModelSpec(
            "hgb_raw", "hgb",
            {"max_iter": 150, "learning_rate": 0.05, "max_depth": 4, "min_samples_leaf": 400,
             "l2_regularization": 5.0, "early_stopping": False, "random_state": seed}, 0.0,
            "Histogram gradient boosting, raw cumulative-return target"),
        "hgb_sqrt_h": ModelSpec(
            "hgb_sqrt_h", "hgb",
            {"max_iter": 150, "learning_rate": 0.05, "max_depth": 4, "min_samples_leaf": 400,
             "l2_regularization": 5.0, "early_stopping": False, "random_state": seed}, 0.5,
            "Histogram gradient boosting on variance-stabilised target y/sqrt(H), rescaled back"),
    }


class HorizonConditionedRegressor(BaseEstimator, RegressorMixin):
    """Single model f(X, H).  Wraps a scikit-learn Pipeline (preprocessing + estimator)
    and optionally trains on y / H**target_power, always returning CUMULATIVE
    simple returns (prediction multiplied back by H**target_power)."""

    def __init__(self, pipeline: Pipeline, target_power: float = 0.0):
        self.pipeline = pipeline
        self.target_power = target_power

    @staticmethod
    def _frame(X: pd.DataFrame) -> pd.DataFrame:
        missing = [c for c in MODEL_INPUT_COLUMNS if c not in X.columns]
        if missing:
            raise DataIntegrityError(f"Model input is missing columns: {missing}")
        Z = X[list(MODEL_INPUT_COLUMNS)].copy()
        for c in CATEGORICAL_FEATURES:
            Z[c] = Z[c].astype(object)
        return Z

    def fit(self, X: pd.DataFrame, y) -> "HorizonConditionedRegressor":
        Z = self._frame(X)
        scale = Z[HORIZON_COL].to_numpy(float) ** self.target_power
        self.pipeline_ = clone(self.pipeline)
        self.pipeline_.fit(Z, np.asarray(y, float) / scale)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        Z = self._frame(X)
        scale = Z[HORIZON_COL].to_numpy(float) ** self.target_power
        return self.pipeline_.predict(Z) * scale


def build_model(spec: ModelSpec) -> HorizonConditionedRegressor:
    if spec.family == "ridge":
        n_num = len(BASE_FEATURES) + 1
        pipe = Pipeline([("prep", build_preprocessor(scale=True)),
                         ("inter", HorizonInteractions(n_numeric=n_num)),
                         ("est", Ridge(**spec.params))])
    elif spec.family == "rf":
        pipe = Pipeline([("prep", build_preprocessor(scale=False)),
                         ("est", RandomForestRegressor(**spec.params))])
    elif spec.family == "hgb":
        pipe = Pipeline([("prep", build_preprocessor(scale=False)),
                         ("est", HistGradientBoostingRegressor(**spec.params))])
    else:
        raise ValueError(f"Unknown model family {spec.family!r}")
    return HorizonConditionedRegressor(pipe, spec.target_power)


# =============================================================================
# 12. MODEL TRAINING
# =============================================================================
def fit_model(spec: ModelSpec, train: pd.DataFrame) -> HorizonConditionedRegressor:
    """Fit a fresh instance of `spec` on `train` (preprocessing learns from train only)."""
    if train.empty:
        raise DataIntegrityError("Empty training set.")
    t0 = time.time()
    model = build_model(spec).fit(train, train["target"].to_numpy())
    log.info("fitted %-15s on %8d rows in %5.1fs", spec.name, len(train), time.time() - t0)
    return model


# =============================================================================
# 14. HORIZON-SPECIFIC EVALUATION  (defined before selection, used by it)
# =============================================================================
def _mean_rank_ic(g: pd.DataFrame, min_assets: int = 10) -> float:
    """Mean over dates of the cross-sectional Spearman correlation (pred vs actual)."""
    ics = []
    for _, d in g.groupby("pos"):
        if len(d) < min_assets:
            continue
        rp, ry = d["pred"].rank().to_numpy(), d["target"].rank().to_numpy()
        if rp.std() == 0 or ry.std() == 0:
            continue
        ics.append(np.corrcoef(rp, ry)[0, 1])
    return float(np.mean(ics)) if ics else float("nan")


def evaluate_by_horizon(model: HorizonConditionedRegressor, ex: pd.DataFrame,
                        baselines: Dict[int, float], split: str,
                        train_horizons: Sequence[int]) -> pd.DataFrame:
    """One row per horizon: n, MAE, RMSE, R2, mean actual/predicted, baseline
    comparison and cross-sectional rank IC.  Never a single pooled number."""
    df = ex[["pos", "ticker", HORIZON_COL, "target"]].copy()
    df["pred"] = model.predict(ex)
    rows = []
    trained_on = set(int(h) for h in train_horizons)
    for h, g in df.groupby(HORIZON_COL):
        h = int(h)
        y, p, b = g["target"].to_numpy(), g["pred"].to_numpy(), baselines[h]
        err = p - y
        mae, rmse = float(np.mean(np.abs(err))), float(np.sqrt(np.mean(err ** 2)))
        sst = float(np.sum((y - y.mean()) ** 2))
        r2 = float(1.0 - np.sum(err ** 2) / sst) if sst > 0 else float("nan")
        b_rmse = float(np.sqrt(np.mean((b - y) ** 2)))
        b_mae = float(np.mean(np.abs(b - y)))
        rows.append({
            "split": split, "horizon_trading_days": h,
            "horizon_kind": "train_grid" if h in trained_on else "interpolation",
            "n_samples": int(len(g)), "n_dates": int(g["pos"].nunique()),
            "mae": mae, "rmse": rmse, "r2": r2,
            "actual_mean_return": float(y.mean()), "predicted_mean_return": float(p.mean()),
            "baseline_mean_return": float(b), "baseline_mae": b_mae, "baseline_rmse": b_rmse,
            "rmse_ratio_vs_baseline": rmse / b_rmse, "mae_ratio_vs_baseline": mae / b_mae,
            "oos_r2_vs_baseline": float(1.0 - (rmse / b_rmse) ** 2),
            "mean_rank_ic": _mean_rank_ic(g),
            "beats_baseline_rmse": bool(rmse < b_rmse),
        })
    return pd.DataFrame(rows).sort_values("horizon_trading_days").reset_index(drop=True)


# =============================================================================
# 13. MODEL SELECTION  (validation data only)
# =============================================================================
def run_model_selection(specs: Dict[str, ModelSpec], candidate_names: Sequence[str],
                        train: pd.DataFrame, val: pd.DataFrame,
                        val_baselines: Dict[int, float], train_horizons: Sequence[int],
                        embargo: int) -> Tuple[ModelSpec, pd.DataFrame, pd.DataFrame]:
    """Select on VALIDATION ONLY.

    Score = mean over validation horizons of (model RMSE / baseline RMSE)
    [macro average: every horizon counts equally, otherwise long horizons with
    larger return variance would dominate a pooled RMSE]; MAE ratio is the
    tie-breaker.  The test period is not an argument of this function.
    """
    assert_chronological_separation(train, val, embargo, "validation")
    summaries, per_h = [], {}
    for name in candidate_names:
        if name not in specs:
            raise ValueError(f"Unknown candidate {name!r}; available: {list(specs)}")
        model = fit_model(specs[name], train)
        tbl = evaluate_by_horizon(model, val, val_baselines, "validation", train_horizons)
        per_h[name] = tbl
        summaries.append({
            "model": name,
            "val_score_rmse_ratio": float(tbl["rmse_ratio_vs_baseline"].mean()),
            "val_score_mae_ratio": float(tbl["mae_ratio_vs_baseline"].mean()),
            "val_macro_rmse": float(tbl["rmse"].mean()),
            "val_macro_mae": float(tbl["mae"].mean()),
            "val_mean_rank_ic": float(tbl["mean_rank_ic"].mean()),
            "n_horizons_beating_baseline": int(tbl["beats_baseline_rmse"].sum()),
            "n_horizons": int(len(tbl)),
        })
        del model
    cand = pd.DataFrame(summaries)
    cand["_k"] = cand["val_score_rmse_ratio"].round(6)
    cand = cand.sort_values(["_k", "val_score_mae_ratio"]).drop(columns="_k").reset_index(drop=True)
    best = cand.loc[0, "model"]
    return specs[best], cand, per_h[best]


# =============================================================================
# 15. FINAL MODEL FITTING   +   full training pipeline
# =============================================================================
@dataclass
class TrainedBundle:
    key: str
    model: HorizonConditionedRegressor
    spec: ModelSpec
    config: MLConfig
    support_table: pd.DataFrame
    supported_range: Tuple[int, int]
    candidate_table: pd.DataFrame
    validation_table: pd.DataFrame
    test_table: pd.DataFrame
    split_info: dict
    training_info: dict
    model_tickers: List[str]
    prediction_pos: int
    prediction_date: str
    trained_at: str
    sklearn_version: str
    module_version: str


def _pos_to_date(prices: pd.DataFrame, pos: int) -> str:
    return str(prices.index[int(pos)].date())


def run_training_pipeline(ds: Dataset, panel: pd.DataFrame, cfg: MLConfig,
                          prediction_pos: int, key: str) -> TrainedBundle:
    """Support check -> chronological split -> selection (validation) ->
    untouched test evaluation -> final fit (labels known at prediction date)."""
    P = ds.prices
    pv = P.to_numpy(float)
    n_prices = len(P)
    if cfg.exclude_synthetic_from_training:
        model_tickers = [t for t in P.columns if not ds.universe.loc[t, "is_synthetic"]]
    else:
        model_tickers = list(P.columns)
    if len(model_tickers) < 5:
        raise DataIntegrityError("Fewer than 5 tickers available for training.")
    tidx_model = np.array([P.columns.get_loc(t) for t in model_tickers])
    pm = panel[panel["tidx"].isin(tidx_model)]

    fp = np.unique(pm["pos"].to_numpy())
    plan = make_split_plan(fp, n_prices, cfg)
    all_h = sorted(set(cfg.train_horizons) | set(cfg.interp_horizons))
    support = compute_horizon_support(fp, n_prices, plan, cfg, all_h)
    h_min, h_max = supported_range_from_table(support)
    train_h = [h for h in sorted(cfg.train_horizons) if h_min <= h <= h_max
               and bool(support.loc[support.horizon_trading_days == h, "in_supported_range"].iloc[0])]
    interp_h = [h for h in sorted(cfg.interp_horizons) if h_min <= h <= h_max and h not in train_h]
    if len(train_h) < 2:
        raise HorizonError(f"Fewer than 2 supported training horizons: {train_h}.")
    eval_h = sorted(set(train_h) | set(interp_h))
    log.info("supported horizon range [%d, %d]; train grid %s; interpolation %s",
             h_min, h_max, train_h, interp_h)

    # ----- examples ----------------------------------------------------------
    anchor = plan.first_pos
    pm_train_grid = pm[on_grid(pm["pos"].to_numpy(), anchor, cfg.train_date_stride)]
    pm_eval_grid = pm[on_grid(pm["pos"].to_numpy(), anchor, cfg.eval_date_stride)]
    ex_train_all = build_multihorizon_examples(pm_train_grid, pv, train_h)
    ex_eval_all = build_multihorizon_examples(pm_eval_grid, pv, eval_h)
    emb = cfg.embargo_days

    train_A = ex_train_all[purged_train_mask(ex_train_all, plan.val_start, emb)]
    val = ex_eval_all[eval_window_mask(ex_eval_all, plan.val_start, plan.test_start, emb)]
    train_B = ex_train_all[purged_train_mask(ex_train_all, plan.test_start, emb)]
    test = ex_eval_all[eval_window_mask(ex_eval_all, plan.test_start, plan.last_pos + 1, 0)]
    final_tr = ex_train_all[(ex_train_all["pos"].to_numpy() <= prediction_pos) &
                            (ex_train_all["target_end_pos"].to_numpy() <= prediction_pos)]

    fp_train_grid = fp[on_grid(fp, anchor, cfg.train_date_stride)]
    base_val = historical_mean_baseline(pv, fp_train_grid, tidx_model, eval_h, plan.val_start, emb)
    base_test = historical_mean_baseline(pv, fp_train_grid, tidx_model, eval_h, plan.test_start, emb)

    # ----- selection on validation only -------------------------------------
    specs = default_model_specs(cfg.random_seed)
    spec, cand_tbl, val_tbl = run_model_selection(
        specs, cfg.candidates, train_A, val, base_val, train_h, emb)
    log.info("selected model: %s", spec.name)

    # ----- untouched test: refit selected spec on train+val (purged vs test) --
    assert_chronological_separation(train_B, test, emb, "test")
    test_model = fit_model(spec, train_B)
    test_tbl = evaluate_by_horizon(test_model, test, base_test, "test", train_h)
    del test_model

    # ----- final model: every label known at the prediction date -------------
    if int(final_tr["target_end_pos"].max()) > prediction_pos:
        raise LeakageError("Final training labels extend beyond the prediction date.")
    model = fit_model(spec, final_tr)

    d = lambda p: _pos_to_date(P, p)  # noqa: E731
    split_info = {
        "method": "chronological; date-based purge on actual label end + embargo",
        "embargo_trading_days": emb,
        "train_selection": {"first_feature_date": d(train_A["pos"].min()),
                            "last_feature_date": d(train_A["pos"].max()),
                            "max_label_end_date": d(train_A["target_end_pos"].max()),
                            "n_rows": int(len(train_A))},
        "validation": {"first_feature_date": d(val["pos"].min()), "last_feature_date": d(val["pos"].max()),
                       "max_label_end_date": d(val["target_end_pos"].max()), "n_rows": int(len(val))},
        "train_for_test": {"last_feature_date": d(train_B["pos"].max()),
                           "max_label_end_date": d(train_B["target_end_pos"].max()),
                           "n_rows": int(len(train_B))},
        "test": {"first_feature_date": d(test["pos"].min()), "last_feature_date": d(test["pos"].max()),
                 "max_label_end_date": d(test["target_end_pos"].max()), "n_rows": int(len(test))},
        "final_training": {"last_feature_date": d(final_tr["pos"].max()),
                           "max_label_end_date": d(final_tr["target_end_pos"].max()),
                           "n_rows": int(len(final_tr))},
    }
    training_info = {
        "train_horizons": train_h, "interpolation_horizons": interp_h,
        "train_date_stride": cfg.train_date_stride, "eval_date_stride": cfg.eval_date_stride,
        "n_training_tickers": len(model_tickers),
        "synthetic_excluded_from_training": bool(cfg.exclude_synthetic_from_training),
        "selection_score": "mean over validation horizons of RMSE/baseline-RMSE (MAE ratio tie-break)",
        "baseline": "historical mean H-day return over the purged training window",
    }
    return TrainedBundle(
        key=key, model=model, spec=spec, config=cfg, support_table=support,
        supported_range=(h_min, h_max), candidate_table=cand_tbl,
        validation_table=val_tbl, test_table=test_tbl, split_info=split_info,
        training_info=training_info, model_tickers=model_tickers,
        prediction_pos=int(prediction_pos), prediction_date=d(prediction_pos),
        trained_at=pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
        sklearn_version=sklearn.__version__, module_version=MODULE_VERSION)


# =============================================================================
# 16. COMMON-DATE PREDICTION
# =============================================================================
def check_asset_universe(asset_ids: Sequence[str], available: Sequence[str],
                         expected_n_assets: Optional[int]) -> dict:
    """Compare the canonical list against what the dataset can serve.  Raises
    IntegrationError on duplicates / missing tickers / wrong count; never
    substitutes anything."""
    ids = [str(a) for a in asset_ids]
    dups = sorted({a for a in ids if ids.count(a) > 1})
    avail = list(available)
    missing = [a for a in ids if a not in set(avail)]
    unexpected = [a for a in avail if a not in set(ids)]
    report = {"n_required": len(ids), "n_available_in_dataset": len(avail),
              "missing_tickers": missing, "unexpected_tickers": unexpected,
              "duplicate_tickers": dups}
    if dups:
        raise IntegrationError(f"Duplicate tickers in asset_ids: {dups}")
    if expected_n_assets is not None and len(ids) != expected_n_assets:
        raise IntegrationError(
            f"Team 5 expects {expected_n_assets} assets but {len(ids)} were requested. Team 5 and the "
            f"ML team must agree on a common investable universe before optimisation. {report}")
    if missing:
        raise IntegrationError(
            f"{len(missing)} required asset(s) have no data in the dataset: {missing}. "
            "No prediction was fabricated; agree on a common universe with Team 5.")
    return report


def find_common_prediction_date(panel: pd.DataFrame, tickers: Sequence[str],
                                prices: pd.DataFrame) -> Tuple[int, pd.Timestamp, dict]:
    """Latest date on which EVERY required ticker has a complete, finite feature
    row.  Dates are never mixed across tickers."""
    sub = panel[panel["ticker"].isin(set(tickers))]
    counts = sub.groupby("pos")["ticker"].nunique()
    full = counts[counts == len(set(tickers))]
    last_per_ticker = sub.groupby("ticker")["pos"].max()
    lag = {t: _pos_to_date(prices, p) for t, p in last_per_ticker.items()
           if p != int(prices.index.size - 1)}
    if full.empty:
        raise IntegrationError("No common date with valid features for all required assets. "
                               f"Last valid feature date per lagging ticker: {lag}")
    pos = int(full.index.max())
    info = {"dataset_last_date": str(prices.index[-1].date()), "lagging_tickers": lag}
    return pos, prices.index[pos], info


def predict_for_date(model: HorizonConditionedRegressor, panel: pd.DataFrame, pos: int,
                     tickers: Sequence[str], horizon_days: int) -> pd.DataFrame:
    rows = panel[(panel["pos"] == pos) & panel["ticker"].isin(set(tickers))]
    rows = rows.drop_duplicates("ticker").set_index("ticker").loc[list(tickers)].reset_index()
    rows[HORIZON_COL] = np.int32(horizon_days)
    mu = model.predict(rows)
    return pd.DataFrame({"ticker": rows["ticker"].to_numpy(), "expected_return": mu})


# =============================================================================
# 17. PREDICTION VALIDATION
# =============================================================================
def validate_predictions(df: pd.DataFrame, horizon_days: int, asset_ids: Sequence[str],
                         cfg: MLConfig) -> None:
    """Raise IntegrationError if ANY part of Team 5's output contract is violated."""
    required = ["ticker", "prediction_date", "expected_return", "horizon_trading_days", "return_unit"]
    miss = [c for c in required if c not in df.columns]
    if miss:
        raise IntegrationError(f"Output is missing columns {miss}")
    if len(df) != len(asset_ids):
        raise IntegrationError(f"Expected {len(asset_ids)} rows, got {len(df)}")
    if df["ticker"].duplicated().any():
        raise IntegrationError(f"Duplicated tickers: {df.loc[df['ticker'].duplicated(), 'ticker'].tolist()}")
    if list(df["ticker"]) != [str(a) for a in asset_ids]:
        raise IntegrationError("Row order does not match the requested canonical asset order.")
    if df["prediction_date"].nunique() != 1:
        raise IntegrationError("More than one prediction_date in the output.")
    if (df["horizon_trading_days"] != horizon_days).any() or df["horizon_trading_days"].nunique() != 1:
        raise IntegrationError("Mixed or wrong horizon in output.")
    if (df["return_unit"] != RETURN_UNIT).any():
        raise IntegrationError(f"return_unit must be '{RETURN_UNIT}'.")
    mu = df["expected_return"].to_numpy(dtype=float)
    if not np.isfinite(mu).all():
        raise IntegrationError(f"Non-finite predictions for: {df.loc[~np.isfinite(mu), 'ticker'].tolist()}")
    if np.abs(mu).max() > cfg.max_plausible_abs_return:
        raise IntegrationError(
            f"|expected_return| up to {np.abs(mu).max():.3f} exceeds {cfg.max_plausible_abs_return}: "
            "suspected percentage/decimal or annualisation error.")


# =============================================================================
# 18. TEAM 5 OUTPUT EXPORT
# =============================================================================
def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o.date())
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"Not JSON serialisable: {type(o)}")


def _clean_nan(obj):
    if isinstance(obj, dict):
        return {k: _clean_nan(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_nan(v) for v in obj]
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def predictions_to_mu_vector(predictions: pd.DataFrame, asset_order: Sequence[str],
                             horizon_days: Optional[int] = None) -> np.ndarray:
    """Team 5 integration helper: DataFrame -> mu_ML (np.ndarray, shape (n,)) aligned
    EXPLICITLY on `asset_order` (never on row order)."""
    if predictions["ticker"].duplicated().any():
        raise IntegrationError("Duplicated tickers in predictions.")
    if predictions["horizon_trading_days"].nunique() != 1:
        raise IntegrationError("Mixed horizons in predictions.")
    if horizon_days is not None and int(predictions["horizon_trading_days"].iloc[0]) != int(horizon_days):
        raise IntegrationError("Prediction horizon differs from the horizon Team 5 uses.")
    if (predictions["return_unit"] != RETURN_UNIT).any():
        raise IntegrationError("Unexpected return unit.")
    s = predictions.set_index("ticker")["expected_return"]
    missing = [a for a in asset_order if a not in s.index]
    if missing:
        raise IntegrationError(f"Assets missing from predictions: {missing}")
    mu = s.loc[list(asset_order)].to_numpy(dtype=float)
    if not np.isfinite(mu).all():
        raise IntegrationError("Non-finite value in mu_ML.")
    return mu


def _nearest_horizon_skill(table: pd.DataFrame, h: int, k: int = 2) -> List[dict]:
    t = table.assign(_d=(table["horizon_trading_days"] - h).abs()).sort_values(["_d", "horizon_trading_days"]).head(k)
    cols = ["horizon_trading_days", "horizon_kind", "rmse", "baseline_rmse",
            "rmse_ratio_vs_baseline", "mean_rank_ic", "beats_baseline_rmse"]
    return t[cols].to_dict("records")


def export_outputs(output_dir: Path, preds: pd.DataFrame, bundle: TrainedBundle, ds: Dataset,
                   report: dict, warnings_list: List[str], horizon_days: int,
                   prediction_date: pd.Timestamp, synthetic_in_output: List[str]) -> Tuple[dict, dict]:
    """Write predicted_returns.csv, model_evaluation.json, horizon_evaluation.csv,
    model_metadata.json.  Returns (paths, metadata)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {k: output_dir / v for k, v in {
        "predicted_returns": "predicted_returns.csv", "model_evaluation": "model_evaluation.json",
        "horizon_evaluation": "horizon_evaluation.csv", "model_metadata": "model_metadata.json"}.items()}
    preds.to_csv(paths["predicted_returns"], index=False, float_format="%.12g")

    horizon_eval = pd.concat([bundle.validation_table, bundle.test_table], ignore_index=True)
    horizon_eval.insert(0, "model", bundle.spec.name)
    horizon_eval.to_csv(paths["horizon_evaluation"], index=False, float_format="%.10g")

    cfg = bundle.config
    test_t = bundle.test_table
    evaluation = {
        "selected_model": {"name": bundle.spec.name, "family": bundle.spec.family,
                           "params": bundle.spec.params, "target_power": bundle.spec.target_power,
                           "description": bundle.spec.description},
        "selection_rule": bundle.training_info["selection_score"],
        "candidate_validation_scores": bundle.candidate_table.to_dict("records"),
        "validation_by_horizon": bundle.validation_table.to_dict("records"),
        "untouched_test_by_horizon": test_t.to_dict("records"),
        "untouched_test_summary": {
            "mean_rmse_ratio_vs_baseline": float(test_t["rmse_ratio_vs_baseline"].mean()),
            "horizons_beating_baseline": int(test_t["beats_baseline_rmse"].sum()),
            "n_horizons": int(len(test_t)),
            "mean_rank_ic": float(test_t["mean_rank_ic"].mean()),
        },
        "supported_horizon_range": list(bundle.supported_range),
        "horizon_support_table": bundle.support_table.to_dict("records"),
        "splits_and_dates": bundle.split_info,
        "training_setup": bundle.training_info,
        "config": asdict(cfg),
        "leakage_controls": [
            "features use prices <= t only", "targets built per ticker from future prices",
            "date-based purge on actual label end + embargo at every boundary",
            "validation labels end before test start (test never influences selection)",
            "preprocessing fitted inside the pipeline on training rows only",
            "final model uses only labels known at the prediction date"],
        "trained_at": bundle.trained_at, "module_version": bundle.module_version,
    }
    paths["model_evaluation"].write_text(
        json.dumps(_clean_nan(evaluation), indent=2, default=_json_default), encoding="utf-8")

    P = ds.prices
    metadata = {
        "prediction_horizon_trading_days": int(horizon_days),
        "prediction_date": str(prediction_date.date()),
        "return_unit": RETURN_UNIT,
        "return_definition": "R = (P_{t+H} - P_t) / P_t, cumulative over H trading days, "
                             "adjusted-close (total-return) prices; NOT annualised, NOT percent",
        "asset_universe": list(preds["ticker"]),
        "n_assets": int(len(preds)),
        "universe_check": report,
        "synthetic_tickers_in_output": synthetic_in_output,
        "feature_names": list(MODEL_INPUT_COLUMNS),
        "model_name": bundle.spec.name, "model_version": cfg.model_version,
        "model_trained_at": bundle.trained_at,
        "dataset_coverage": {"file": ds.path.name, "sha256": ds.sha256,
                             "first_date": str(P.index[0].date()), "last_date": str(P.index[-1].date()),
                             "n_trading_days": int(len(P)), "n_assets_in_dataset": int(P.shape[1])},
        "supported_horizon_range_trading_days": list(bundle.supported_range),
        "horizons_validated_individually": sorted(
            int(h) for h in bundle.test_table["horizon_trading_days"]),
        "forecast_skill_at_nearest_validated_horizons_test": _nearest_horizon_skill(test_t, horizon_days),
        "covariance_requirement": f"Team 5 must supply a covariance matrix of {horizon_days}-trading-day "
                                  "simple returns for the same asset order (not rescaled inside the ML module).",
        "warnings": warnings_list,
        "prediction_timestamp": str(preds["prediction_timestamp"].iloc[0]),
    }
    paths["model_metadata"].write_text(
        json.dumps(_clean_nan(metadata), indent=2, default=_json_default), encoding="utf-8")
    return paths, metadata


# =============================================================================
# 19. MAIN PUBLIC INTERFACE
# =============================================================================
@dataclass
class PredictionResult:
    predictions: pd.DataFrame
    horizon_days: int
    prediction_date: pd.Timestamp
    metadata: dict
    warnings: List[str]
    output_paths: Dict[str, Path] = field(default_factory=dict)

    def to_mu_vector(self, asset_order: Sequence[str]) -> np.ndarray:
        """mu_ML,H as np.ndarray aligned on Team 5's canonical `asset_order`."""
        return predictions_to_mu_vector(self.predictions, asset_order, self.horizon_days)


_BUNDLE_CACHE: Dict[str, TrainedBundle] = {}


def clear_model_cache() -> None:
    _BUNDLE_CACHE.clear()
    _DATASET_CACHE.clear()


def _cache_key(ds: Dataset, cfg: MLConfig, prediction_pos: int) -> str:
    payload = json.dumps({"sha": ds.sha256, "cfg": asdict(cfg), "pos": int(prediction_pos),
                          "sk": sklearn.__version__, "mod": MODULE_VERSION}, sort_keys=True, default=str)
    return hashlib.sha1(payload.encode()).hexdigest()[:16]


def _get_or_train_bundle(ds: Dataset, panel: pd.DataFrame, cfg: MLConfig, prediction_pos: int,
                         output_dir: Path, force_retrain: bool) -> TrainedBundle:
    """Reuse a model ONLY if dataset hash, config, prediction date and library
    version all match.  The model is horizon-conditioned, so one fitted model
    safely serves every H inside the validated range."""
    key = _cache_key(ds, cfg, prediction_pos)
    art = output_dir / "artifacts" / f"model_{key}.joblib"
    if not force_retrain:
        if key in _BUNDLE_CACHE:
            return _BUNDLE_CACHE[key]
        if art.is_file():
            try:
                b = joblib.load(art)
                if isinstance(b, TrainedBundle) and b.key == key:
                    _BUNDLE_CACHE[key] = b
                    log.info("loaded cached model %s", art.name)
                    return b
            except Exception as exc:  # incompatible pickle -> retrain
                log.warning("cache %s unusable (%s); retraining.", art.name, exc)
    bundle = run_training_pipeline(ds, panel, cfg, prediction_pos, key)
    art.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, art, compress=3)
    _BUNDLE_CACHE[key] = bundle
    return bundle


def get_supported_horizon_range(dataset_path: str | Path,
                                config: Optional[MLConfig] = None) -> Tuple[int, int]:
    """(min, max) supported horizon in trading days for this dataset (for the UI slider)."""
    cfg = config or MLConfig()
    ds = load_dataset(dataset_path)
    panel = build_feature_panel(ds.prices, ds.universe)
    fp = np.unique(panel["pos"].to_numpy())
    plan = make_split_plan(fp, len(ds.prices), cfg)
    tbl = compute_horizon_support(fp, len(ds.prices), plan, cfg, cfg.train_horizons)
    return supported_range_from_table(tbl)


def predict_expected_returns(dataset_path: str | Path, horizon_days: int,
                             asset_ids: Optional[Sequence[str]] = None, *,
                             output_dir: str | Path = "ml_output",
                             expected_n_assets: Optional[int] = None,
                             config: Optional[MLConfig] = None,
                             force_retrain: bool = False,
                             write_outputs: bool = True) -> PredictionResult:
    """Expected returns over the next `horizon_days` TRADING days for every asset.

    Parameters
    ----------
    dataset_path       workbook with Universe + Prices_Daily.
    horizon_days       positive int, inside the validated range (else HorizonError).
    asset_ids          canonical ordered ticker list from Team 5.  Default: all
                       Universe rows with role == 'Asset', in Universe order.
    expected_n_assets  e.g. 112; a mismatch raises IntegrationError.
    """
    cfg = config or MLConfig()
    h = validate_horizon_value(horizon_days)          # fail fast, before any I/O
    out_dir = Path(output_dir)
    ds = load_dataset(dataset_path)

    # --- horizon support (data-driven, no silent substitution/extrapolation)
    panel = build_feature_panel(ds.prices, ds.universe)
    fp = np.unique(panel["pos"].to_numpy())
    plan = make_split_plan(fp, len(ds.prices), cfg)
    support = compute_horizon_support(fp, len(ds.prices), plan, cfg, cfg.train_horizons)
    h_min, h_max = supported_range_from_table(support)
    if not (h_min <= h <= h_max):
        raise HorizonError(
            f"horizon_days={h} is outside the validated range [{h_min}, {h_max}] trading days. "
            "No extrapolation is performed. Reasons for excluded horizons: "
            f"{support.loc[~support['sufficient_data'], ['horizon_trading_days', 'reason']].to_dict('records')}")

    # --- asset universe (explicit, ordered)
    ids = list(ds.universe.index) if asset_ids is None else [str(a) for a in asset_ids]
    report = check_asset_universe(ids, list(ds.universe.index), expected_n_assets)

    # --- common prediction date
    pred_pos, pred_date, date_info = find_common_prediction_date(panel, ids, ds.prices)

    # --- model (train or safely reuse)
    bundle = _get_or_train_bundle(ds, panel, cfg, pred_pos, out_dir, force_retrain)
    if not (bundle.supported_range[0] <= h <= bundle.supported_range[1]):
        raise HorizonError(f"horizon_days={h} outside the model's validated range {bundle.supported_range}.")

    # --- predict, assemble, validate
    mu = predict_for_date(bundle.model, panel, pred_pos, ids, h)
    now = pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")
    synth = [t for t in ids if bool(ds.universe.loc[t, "is_synthetic"])]
    preds = pd.DataFrame({
        "ticker": mu["ticker"].to_numpy(),
        "prediction_date": str(pred_date.date()),
        "expected_return": mu["expected_return"].to_numpy(float),
        "horizon_trading_days": np.int64(h),
        "return_unit": RETURN_UNIT,
        "is_synthetic_asset": [t in set(synth) for t in ids],
        "model_name": bundle.spec.name, "model_version": cfg.model_version,
        "prediction_timestamp": now})
    validate_predictions(preds, h, ids, cfg)

    # --- honest warnings
    warns: List[str] = []
    if date_info["lagging_tickers"]:
        warns.append(f"Common prediction date {pred_date.date()} is earlier than the dataset end "
                     f"({date_info['dataset_last_date']}) because some tickers lack later valid features: "
                     f"{list(date_info['lagging_tickers'])[:10]}")
    age = (pd.Timestamp.now().normalize() - pred_date.normalize()).days
    if age > cfg.stale_warning_days:
        warns.append(f"Predictions are as of {pred_date.date()} ({age} calendar days old): refresh the dataset "
                     "if the investor needs current information.")
    if synth:
        warns.append(f"{synth} are SYNTHETIC assets (simulated prices, README of the dataset). "
                     "Their predictions are model outputs on simulated dynamics, not forecasts of real assets.")
    near = _nearest_horizon_skill(bundle.test_table, h)
    if all(not r["beats_baseline_rmse"] for r in near):
        warns.append("On the untouched test period the model does NOT beat the historical-mean baseline at "
                     f"the nearest validated horizons {[r['horizon_trading_days'] for r in near]}: "
                     "treat mu_ML as a weak signal.")
    if bundle.candidate_table.loc[0, "val_score_rmse_ratio"] >= 1.0:
        warns.append("The selected model did not beat the historical-mean baseline on validation.")
    warns.append("Dataset universe = current large caps (survivorship bias, README): absolute levels of "
                 "mu_ML are biased upward; the same bias affects the statistical portfolio.")

    paths: Dict[str, Path] = {}
    meta: dict = {}
    if write_outputs:
        paths, meta = export_outputs(out_dir, preds, bundle, ds, report, warns, h, pred_date, synth)
    return PredictionResult(preds, h, pred_date, meta, warns, paths)


# =============================================================================
# TESTS  (run with:  python ml_expected_returns.py --self-test [--dataset FILE])
# =============================================================================
def _synthetic_frames(n_tickers: int = 14, n_days: int = 900, seed: int = 0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2015-01-01", periods=n_days)
    tickers = [f"T{i:03d}" for i in range(n_tickers)]
    sectors = ["Tech", "Energy", "Health", "Util"]
    common = rng.normal(0.0003, 0.008, size=(n_days, 1))
    idio = rng.normal(0.0002, 0.012, size=(n_days, n_tickers))
    prices = 50.0 * np.exp(np.cumsum(common + idio, axis=0))
    px = pd.DataFrame(prices, index=dates, columns=tickers)
    px.insert(0, "date", dates)
    uni = pd.DataFrame({"ticker": tickers, "name": tickers, "asset_class": "Equity",
                        "sector": [sectors[i % 4] for i in range(n_tickers)], "role": "Asset",
                        "data_source": "real"})
    return px.reset_index(drop=True), uni


def _write_workbook(path: Path, px: pd.DataFrame, uni: pd.DataFrame) -> Path:
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        uni.to_excel(w, sheet_name=UNIVERSE_SHEET, index=False)
        px.to_excel(w, sheet_name=PRICE_SHEET, index=False)
    return path


def _test_cfg(**kw) -> MLConfig:
    base = dict(train_horizons=(5, 10, 20), interp_horizons=(7, 15), train_date_stride=5,
                eval_date_stride=5, min_labelled_dates=100, min_effective_periods=10,
                min_eval_dates=20, candidates=("ridge_interact",), embargo_days=3)
    base.update(kw)
    return MLConfig(**base)


def _expect(exc_type, fn, *a, contains: Optional[str] = None, **k):
    try:
        fn(*a, **k)
    except exc_type as e:
        if contains is not None:
            assert contains in str(e), f"message {str(e)!r} lacks {contains!r}"
        return
    raise AssertionError(f"{exc_type.__name__} not raised")


def run_self_tests(dataset_path: Optional[str | Path] = None) -> bool:
    """Execute all checks; returns True when everything passes."""
    results: List[Tuple[str, bool, str]] = []
    tmp = Path(tempfile.mkdtemp(prefix="mlq_"))
    px0, uni0 = _synthetic_frames()
    wb = _write_workbook(tmp / "base.xlsx", px0, uni0)
    cfg = _test_cfg()
    shared_out = tmp / "out_shared"

    def run(name, fn):
        try:
            fn()
            results.append((name, True, ""))
        except Exception as e:  # noqa: BLE001
            results.append((name, False, f"{type(e).__name__}: {e}"))

    # ------------------------------- data integrity --------------------------
    def t_missing_columns():
        _expect(DataIntegrityError, build_dataset, px0.rename(columns={"date": "dt"}), uni0, contains="'date'")
        _expect(DataIntegrityError, build_dataset, px0, uni0.drop(columns=["sector"]), contains="sector")

    def t_missing_tickers():
        ids = list(uni0["ticker"]) + ["ZZZZ"]
        _expect(IntegrationError, predict_expected_returns, wb, 10, ids, output_dir=shared_out,
                config=cfg, contains="ZZZZ")
        _expect(IntegrationError, predict_expected_returns, wb, 10, list(uni0["ticker"])[:13],
                output_dir=shared_out, config=cfg, expected_n_assets=14, contains="expects 14")

    def t_duplicate_rows():
        dup = pd.concat([px0, px0.iloc[[5]]], ignore_index=True)
        _expect(DataIntegrityError, build_dataset, dup, uni0, contains="duplicated date")
        _expect(IntegrationError, check_asset_universe, ["A", "A"], ["A"], None, contains="Duplicate")

    def t_missing_prices():
        p = px0.copy()
        p.loc[100:140, "T003"] = np.nan                   # > 1 % missing
        _expect(DataIntegrityError, build_dataset, p, uni0, contains="missing prices")
        p = px0.copy()
        p.loc[len(p) - 1, "T005"] = np.nan                # last row missing for one ticker
        w = _write_workbook(tmp / "nan_last.xlsx", p, uni0)
        r = predict_expected_returns(w, 10, config=cfg, output_dir=tmp / "out_nan")
        assert r.prediction_date == pd.Timestamp(px0["date"].iloc[-2]), "common date must move back"
        assert r.predictions["prediction_date"].nunique() == 1
        assert any("earlier than the dataset end" in x for x in r.warnings)

    def t_infinite_and_invalid():
        p = px0.copy(); p.loc[50, "T001"] = np.inf
        _expect(DataIntegrityError, build_dataset, p, uni0, contains="Infinite")
        p = px0.copy(); p.loc[50, "T001"] = -3.0
        _expect(DataIntegrityError, build_dataset, p, uni0, contains="Non-positive")
        p = px0.copy(); p["date"] = p["date"].astype(object); p.loc[10, "date"] = "not a date"
        _expect(DataIntegrityError, build_dataset, p, uni0, contains="invalid")

    def t_insufficient_history():
        _expect(DataIntegrityError, build_dataset, px0.iloc[:60], uni0, contains="Insufficient history")

    # ------------------------------- horizon behaviour -----------------------
    def t_horizons_valid():
        for h in (5, 12, 20):                              # short / intermediate (interp.) / longest
            r = predict_expected_returns(wb, h, config=cfg, output_dir=shared_out)
            assert (r.predictions["horizon_trading_days"] == h).all()
            assert np.isfinite(r.predictions["expected_return"]).all()

    def t_horizons_invalid():
        for bad in (0, -5, 55.5, "55", True, None):
            _expect(HorizonError, predict_expected_returns, wb, bad, config=cfg, output_dir=shared_out)
        _expect(HorizonError, predict_expected_returns, wb, 21, config=cfg, output_dir=shared_out,
                contains="outside the validated range")
        _expect(HorizonError, predict_expected_returns, wb, 4, config=cfg, output_dir=shared_out)

    def t_horizon_insufficient_examples():
        c = _test_cfg(train_horizons=(5, 10, 20, 400), interp_horizons=(7,))
        _expect(HorizonError, predict_expected_returns, wb, 400, config=c, output_dir=tmp / "out_ins",
                contains="outside the validated range")
        lo, hi = get_supported_horizon_range(wb, c)
        assert (lo, hi) == (5, 20), (lo, hi)

    # ------------------------------- ML integrity ----------------------------
    ds0 = build_dataset(px0, uni0, cfg=cfg)
    pv0 = ds0.prices.to_numpy(float)

    def t_target_future_same_ticker():
        h = 10
        T = compute_horizon_target_matrix(pv0, h)
        assert np.allclose(T[:-h], pv0[h:] / pv0[:-h] - 1)
        assert np.isnan(T[-h:]).all(), "last H rows must have no label"
        p2 = pv0.copy(); p2[:, 1] *= 3.0                    # change ticker 1 only
        T2 = compute_horizon_target_matrix(p2, h)
        assert np.allclose(T[:, 0], T2[:, 0], equal_nan=True), "cross-ticker contamination"
        p3 = pv0.copy(); p3[300 + h:, 0] *= 5.0             # change prices AFTER t+H
        assert np.allclose(compute_horizon_target_matrix(p3, h)[:300, 0], T[:300, 0])

    def t_features_causal():
        k = 500
        full = build_feature_panel(ds0.prices, ds0.universe)
        trunc = build_feature_panel(ds0.prices.iloc[: k + 1], ds0.universe)
        a = full[full["pos"] == k].set_index("ticker")[list(BASE_FEATURES)]
        b = trunc[trunc["pos"] == k].set_index("ticker")[list(BASE_FEATURES)].loc[a.index]
        assert np.allclose(a.to_numpy(), b.to_numpy()), "features depend on the future"
        pf = ds0.prices.copy(); pf.iloc[k + 1:] = pf.iloc[k + 1:] * 7.0
        alt = build_feature_panel(pf, ds0.universe)
        c = alt[alt["pos"] <= k].reset_index(drop=True)[list(BASE_FEATURES)]
        d = full[full["pos"] <= k].reset_index(drop=True)[list(BASE_FEATURES)]
        assert np.allclose(c.to_numpy(), d.to_numpy()), "past features changed when future prices changed"

    panel0 = build_feature_panel(ds0.prices, ds0.universe)
    fp0 = np.unique(panel0["pos"].to_numpy())
    plan0 = make_split_plan(fp0, len(ds0.prices), cfg)

    def t_split_chronology_and_purge():
        ex = build_multihorizon_examples(panel0, pv0, (5, 10, 20))
        tr = ex[purged_train_mask(ex, plan0.val_start, cfg.embargo_days)]
        va = ex[eval_window_mask(ex, plan0.val_start, plan0.test_start, cfg.embargo_days)]
        te = ex[eval_window_mask(ex, plan0.test_start, plan0.last_pos + 1, 0)]
        assert tr["pos"].max() < va["pos"].min() <= va["pos"].max() < te["pos"].min(), "not chronological"
        assert tr["target_end_pos"].max() + cfg.embargo_days < plan0.val_start, "train labels overlap validation"
        assert va["target_end_pos"].max() + cfg.embargo_days < plan0.test_start, "val labels touch test"
        assert (ex.loc[ex["pos"] < plan0.val_start, "target_end_pos"] >= plan0.val_start).any(), "no purge needed?"
        assert_chronological_separation(tr, va, cfg.embargo_days)
        naive = ex[ex["pos"] < plan0.val_start]              # un-purged training set MUST be rejected
        _expect(LeakageError, assert_chronological_separation, naive, va, cfg.embargo_days)

    def t_test_not_used_for_selection():
        cfg2 = _test_cfg(candidates=("ridge_interact", "hgb_sqrt_h"))
        px_b = px0.copy()
        _, test_start_pos = plan0.val_start, plan0.test_start
        rng = np.random.default_rng(1)
        cols = [c for c in px_b.columns if c != "date"]
        px_b.loc[test_start_pos:, cols] = px_b.loc[test_start_pos:, cols].to_numpy() * rng.uniform(0.2, 5, (len(px_b) - test_start_pos, len(cols)))
        b = []
        for px in (px0, px_b):
            d = build_dataset(px, uni0, cfg=cfg2)
            pn = build_feature_panel(d.prices, d.universe)
            b.append(run_training_pipeline(d, pn, cfg2, len(d.prices) - 1, "k"))
        assert b[0].spec.name == b[1].spec.name
        pd.testing.assert_frame_equal(b[0].candidate_table, b[1].candidate_table)
        pd.testing.assert_frame_equal(b[0].validation_table, b[1].validation_table)
        assert not np.allclose(b[0].test_table["rmse"], b[1].test_table["rmse"]), "test metrics should differ"

    def t_horizon_report_and_final_labels():
        c = _test_cfg()
        bundle = run_training_pipeline(ds0, panel0, c, len(ds0.prices) - 20, "k")   # earlier prediction date
        for t in (bundle.validation_table, bundle.test_table):
            assert set(t["horizon_trading_days"]) == {5, 7, 10, 15, 20}
            for col in ("n_samples", "mae", "rmse", "r2", "actual_mean_return", "predicted_mean_return",
                        "baseline_rmse", "rmse_ratio_vs_baseline"):
                assert col in t.columns
            assert set(t.loc[t.horizon_kind == "interpolation", "horizon_trading_days"]) == {7, 15}
        last_label = pd.Timestamp(bundle.split_info["final_training"]["max_label_end_date"])
        assert last_label <= pd.Timestamp(bundle.prediction_date), "final model saw labels from the future"

    # ------------------------------- Team 5 compatibility -------------------
    def t_team5_contract():
        px, uni = _synthetic_frames(n_tickers=112, n_days=700, seed=3)
        w = _write_workbook(tmp / "u112.xlsx", px, uni)
        canon = list(reversed(list(uni["ticker"])))        # arbitrary canonical order
        r = predict_expected_returns(w, 12, canon, output_dir=tmp / "out112", expected_n_assets=112,
                                     config=_test_cfg(min_labelled_dates=100))
        d = r.predictions
        assert len(d) == 112 and d["ticker"].is_unique and list(d["ticker"]) == canon
        assert d["prediction_date"].nunique() == 1 and (d["horizon_trading_days"] == 12).all()
        assert (d["return_unit"] == RETURN_UNIT).all() and np.isfinite(d["expected_return"]).all()
        mu = r.to_mu_vector(canon)
        assert mu.shape == (112,) and np.allclose(mu, d["expected_return"].to_numpy())
        shuffled = d.sample(frac=1.0, random_state=1)
        assert np.allclose(predictions_to_mu_vector(shuffled, canon), mu), "alignment must not rely on row order"
        csv = pd.read_csv(tmp / "out112" / "predicted_returns.csv")
        for col in ("ticker", "prediction_date", "expected_return", "horizon_trading_days", "return_unit"):
            assert col in csv.columns
        assert len(csv) == 112 and csv["ticker"].is_unique

    for nm, fn in [
        ("data: missing columns", t_missing_columns), ("data: missing tickers", t_missing_tickers),
        ("data: duplicate rows", t_duplicate_rows), ("data: missing prices", t_missing_prices),
        ("data: infinite/invalid values & dates", t_infinite_and_invalid),
        ("data: insufficient history", t_insufficient_history),
        ("horizon: short/intermediate/long valid", t_horizons_valid),
        ("horizon: invalid / beyond max", t_horizons_invalid),
        ("horizon: insufficient training examples", t_horizon_insufficient_examples),
        ("ml: target uses future prices, same ticker only", t_target_future_same_ticker),
        ("ml: features are causal", t_features_causal),
        ("ml: chronological split + purge at boundaries", t_split_chronology_and_purge),
        ("ml: test period never influences selection", t_test_not_used_for_selection),
        ("ml: per-horizon report; final labels known at pred. date", t_horizon_report_and_final_labels),
        ("team5: 112 assets, order, date, units, horizon", t_team5_contract)]:
        run(nm, fn)

    if dataset_path is not None:                                   # real-dataset checks
        def t_real():
            ds = load_dataset(dataset_path)
            assert ds.prices.shape[1] == 112, f"{ds.prices.shape[1]} assets in dataset"
            r = predict_expected_returns(dataset_path, 55, list(ds.universe.index),
                                         output_dir=tmp / "out_real", expected_n_assets=112)
            assert len(r.predictions) == 112 and r.predictions["ticker"].is_unique
            assert np.isfinite(r.predictions["expected_return"]).all()
        run("real dataset: 112 assets, H=55", t_real)

    print("\n" + "=" * 78 + "\nSELF-TEST RESULTS\n" + "=" * 78)
    for nm, ok, msg in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {nm}" + (f"\n        {msg}" if msg else ""))
    n_ok = sum(ok for _, ok, _ in results)
    print(f"\n{n_ok}/{len(results)} passed")
    return n_ok == len(results)


# =============================================================================
# 20. OPTIONAL COMMAND-LINE EXECUTION
# =============================================================================
def _read_asset_ids(path: Path) -> List[str]:
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path)
        col = "ticker" if "ticker" in df.columns else df.columns[0]
        return [str(x).strip() for x in df[col].dropna()]
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ML expected returns for Team 5 (dynamic horizon).")
    ap.add_argument("--dataset", type=Path, help="portfolio dataset workbook (.xlsx)")
    ap.add_argument("--horizon", type=int, help="investment horizon in TRADING days")
    ap.add_argument("--output-dir", type=Path, default=Path("ml_output"))
    ap.add_argument("--asset-ids-file", type=Path, help="canonical ordered tickers (.txt one per line, or .csv)")
    ap.add_argument("--expected-n-assets", type=int, default=None, help="e.g. 112")
    ap.add_argument("--force-retrain", action="store_true")
    ap.add_argument("--inspect-only", action="store_true")
    ap.add_argument("--verify-features-sheet", action="store_true", help="slow (~1 min) consistency check")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s")
    if a.self_test:
        return 0 if run_self_tests(a.dataset) else 1
    if a.dataset is None:
        ap.error("--dataset is required")
    if a.inspect_only:
        print_inspection_report(inspect_dataset(a.dataset))
        return 0
    if a.verify_features_sheet:
        print(verify_features_against_sheet(a.dataset).to_string(index=False))
        return 0
    if a.horizon is None:
        ap.error("--horizon is required")
    ids = _read_asset_ids(a.asset_ids_file) if a.asset_ids_file else None
    try:
        res = predict_expected_returns(a.dataset, a.horizon, ids, output_dir=a.output_dir,
                                       expected_n_assets=a.expected_n_assets,
                                       force_retrain=a.force_retrain)
    except MLModuleError as exc:
        print(f"\nERROR ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2
    print(f"\nH = {res.horizon_days} trading days | prediction_date = {res.prediction_date.date()} | "
          f"{len(res.predictions)} assets | model = {res.predictions['model_name'].iloc[0]}")
    print(res.predictions.head(8).to_string(index=False))
    print("\nWARNINGS:")
    for w in res.warnings:
        print(" -", w)
    print("\nFiles:", {k: str(v) for k, v in res.output_paths.items()})
    return 0


if __name__ == "__main__":
    # Re-import under the real module name so joblib pickles reference
    # `ml_expected_returns.*` (loadable from the Streamlit app), not `__main__.*`.
    import importlib
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(importlib.import_module(Path(__file__).stem).main())