from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import (
    CATEGORICAL_FEATURES,
    MIN_SAMPLES_LEAF,
    N_ESTIMATORS,
    N_JOBS,
    NUMERIC_FEATURES,
    RANDOM_STATE,
    RAW_NUMERIC_FEATURES,
    RIDGE_ALPHA,
)

TARGET = "target_return"
REQUIRED_FEATURE_COLUMNS = {"date", "ticker", "sector", *RAW_NUMERIC_FEATURES}
VALID_UNITS = {"day", "week", "month", "year"}


def normalize_horizon(horizon_value: int, horizon_unit: str) -> tuple[int, str, pd.DateOffset | pd.Timedelta]:
    """Validate a client-selected calendar horizon and build its date offset."""
    try:
        numeric_value = float(horizon_value)
    except (TypeError, ValueError) as exc:
        raise ValueError("horizon_value must be a positive whole number.") from exc
    if not np.isfinite(numeric_value) or numeric_value < 1 or not numeric_value.is_integer():
        raise ValueError("horizon_value must be a positive whole number.")
    value = int(numeric_value)
    unit = str(horizon_unit).strip().lower().rstrip("s")
    if unit not in VALID_UNITS:
        raise ValueError("horizon_unit must be one of: days, weeks, months, years.")
    if unit == "day":
        offset: pd.DateOffset | pd.Timedelta = pd.Timedelta(days=value)
    elif unit == "week":
        offset = pd.Timedelta(weeks=value)
    elif unit == "month":
        offset = pd.DateOffset(months=value)
    else:
        offset = pd.DateOffset(years=value)
    return value, unit, offset


def _build_horizon_targets(prices: pd.DataFrame, offset: pd.DateOffset | pd.Timedelta) -> pd.DataFrame:
    """Build forward simple returns to the first trading date on/after calendar t + horizon."""
    if "date" not in prices.columns:
        raise ValueError("Prices_Daily must have a 'date' column.")
    wide = prices.copy()
    wide["date"] = pd.to_datetime(wide["date"], errors="coerce")
    long = wide.melt(id_vars="date", var_name="ticker", value_name="price")
    long["ticker"] = long["ticker"].astype("string").str.strip().str.upper()
    long["price"] = pd.to_numeric(long["price"], errors="coerce")
    long = long.dropna(subset=["date", "ticker", "price"])

    target_parts = []
    for ticker, group in long.groupby("ticker", sort=False):
        group = group.sort_values("date", kind="stable")
        dates = pd.DatetimeIndex(group["date"])
        values = group["price"].to_numpy(dtype=float)
        desired_dates = dates + offset
        future_positions = dates.searchsorted(desired_dates, side="left")
        valid = future_positions < len(dates)
        if not valid.any():
            continue
        row_positions = np.flatnonzero(valid)
        future_positions = future_positions[valid]
        target_parts.append(pd.DataFrame({
            "date": dates.take(row_positions),
            "ticker": ticker,
            TARGET: values[future_positions] / values[row_positions] - 1.0,
            "target_end_date": dates.take(future_positions),
        }))
    if not target_parts:
        raise ValueError("No future price rows are available for this horizon.")
    return pd.concat(target_parts, ignore_index=True)


def load_horizon_data(
    workbook_path: str | Path,
    horizon_value: int,
    horizon_unit: str,
    features_sheet: str = "Features_ML",
    prices_sheet: str = "Prices_Daily",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load features and create the selected-horizon target from daily prices."""
    path = Path(workbook_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")
    value, unit, offset = normalize_horizon(horizon_value, horizon_unit)
    features = pd.read_excel(path, sheet_name=features_sheet, engine="openpyxl")
    prices = pd.read_excel(path, sheet_name=prices_sheet, engine="openpyxl")
    missing = sorted(REQUIRED_FEATURE_COLUMNS.difference(features.columns))
    if missing:
        raise ValueError(f"Sheet {features_sheet!r} is missing required columns: {missing}")

    features = features.copy()
    features["date"] = pd.to_datetime(features["date"], errors="coerce")
    features["ticker"] = features["ticker"].astype("string").str.strip().str.upper()
    features["sector"] = features["sector"].astype("string").fillna("Unknown")
    for column in RAW_NUMERIC_FEATURES:
        features[column] = pd.to_numeric(features[column], errors="coerce")
    features = features.dropna(subset=["date", "ticker"])
    targets = _build_horizon_targets(prices, offset)
    frame = features.merge(targets, on=["date", "ticker"], how="left", validate="one_to_one")

    # Remove dollar-price scale effects before training one model across securities.
    denominator = frame["ma_20"].replace(0, np.nan)
    frame["ma_5_to_ma_20"] = frame["ma_5"] / denominator
    frame["momentum_20d_over_ma_20"] = frame["momentum_20d"] / denominator
    frame = frame.sort_values(["date", "ticker"], kind="stable").reset_index(drop=True)
    horizon = {
        "value": value,
        "unit": unit,
        "label": f"{value}{unit}{'' if value == 1 else 's'}",
        "target": TARGET,
        "target_definition": "P(first trading date on/after date + calendar horizon) / P(date) - 1",
        "calendar_offset": str(offset),
    }
    return frame, horizon


def _make_model(name: str) -> Pipeline:
    numeric = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
    ])
    categorical = Pipeline([
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
    ])
    preprocessing = ColumnTransformer([
        ("numeric", numeric, NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])
    if name == "random_forest":
        regressor = RandomForestRegressor(
            n_estimators=N_ESTIMATORS,
            min_samples_leaf=MIN_SAMPLES_LEAF,
            max_features=0.8,
            random_state=RANDOM_STATE,
            n_jobs=N_JOBS,
        )
    elif name == "ridge":
        regressor = Ridge(alpha=RIDGE_ALPHA, solver="lsqr")
    else:
        raise ValueError(f"Unknown model: {name}")
    return Pipeline([("features", preprocessing), ("regressor", regressor)])


def _metrics(actual: pd.Series, predicted: np.ndarray) -> dict[str, float | int]:
    y = actual.to_numpy(dtype=float)
    p = np.asarray(predicted, dtype=float)
    errors = p - y
    total = float(np.square(y - y.mean()).sum())
    residual = float(np.square(errors).sum())
    return {
        "n": int(len(y)),
        "mae": float(np.mean(np.abs(errors))),
        "rmse": float(np.sqrt(np.mean(np.square(errors)))),
        "r2": float(1.0 - residual / total) if total > 0 else float("nan"),
        "actual_mean": float(y.mean()),
        "predicted_mean": float(p.mean()),
    }


def _date_splits(frame: pd.DataFrame):
    """Use chronological partitions; labels must end before the next partition starts."""
    labeled = frame.dropna(subset=[TARGET, "target_end_date"]).copy()
    dates = pd.Index(sorted(labeled["date"].unique()))
    if len(dates) < 10:
        raise ValueError("Not enough labeled dates for chronological validation and test.")
    validation_start = pd.Timestamp(dates[int(len(dates) * 0.60)])
    test_start = pd.Timestamp(dates[int(len(dates) * 0.80)])
    train = labeled[(labeled["date"] < validation_start) & (labeled["target_end_date"] < validation_start)]
    validation = labeled[
        (labeled["date"] >= validation_start)
        & (labeled["date"] < test_start)
        & (labeled["target_end_date"] < test_start)
    ]
    pretest = labeled[(labeled["date"] < test_start) & (labeled["target_end_date"] < test_start)]
    test = labeled[labeled["date"] >= test_start]
    if any(part.empty for part in (train, validation, pretest, test)):
        raise ValueError(
            "This horizon leaves too little history for train/validation/test. "
            "Choose a shorter horizon or add more historical data."
        )
    return train, validation, pretest, test, validation_start, test_start


def compare_and_evaluate(frame: pd.DataFrame, horizon: dict[str, Any]):
    train, validation, pretest, test, validation_start, test_start = _date_splits(frame)
    columns = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    validation_predictions = validation[["date", "ticker", "sector", TARGET, "target_end_date"]].copy()
    validation_metrics = {}
    for name in ("random_forest", "ridge"):
        model = _make_model(name)
        model.fit(train[columns], train[TARGET])
        predicted = model.predict(validation[columns])
        validation_predictions[f"{name}_prediction"] = predicted
        validation_metrics[name] = _metrics(validation[TARGET], predicted)
    validation_predictions["historical_mean_baseline"] = validation_predictions["ticker"].map(
        train.groupby("ticker")[TARGET].mean()
    )
    validation_metrics["historical_mean_baseline"] = _metrics(
        validation[TARGET], validation_predictions["historical_mean_baseline"].to_numpy()
    )
    selected = min(("random_forest", "ridge"), key=lambda name: (
        validation_metrics[name]["rmse"], validation_metrics[name]["mae"]
    ))

    test_model = _make_model(selected)
    test_model.fit(pretest[columns], pretest[TARGET])
    test_predictions = test[["date", "ticker", "sector", TARGET, "target_end_date"]].copy()
    test_predictions["selected_model_prediction"] = test_model.predict(test[columns])
    test_predictions["historical_mean_baseline"] = test_predictions["ticker"].map(
        pretest.groupby("ticker")[TARGET].mean()
    )
    test_metrics = {
        "selected_model": _metrics(test[TARGET], test_predictions["selected_model_prediction"].to_numpy()),
        "historical_mean_baseline": _metrics(test[TARGET], test_predictions["historical_mean_baseline"].to_numpy()),
    }
    report = {
        "horizon": horizon,
        "selected_model": selected,
        "selection_rule": "Choose lower validation RMSE between Random Forest and Ridge; break ties by MAE.",
        "validation_start": validation_start.date().isoformat(),
        "test_start": test_start.date().isoformat(),
        "validation_train_rows": int(len(train)),
        "validation_rows": int(len(validation)),
        "test_train_rows": int(len(pretest)),
        "test_rows": int(len(test)),
        "validation_metrics": validation_metrics,
        "selected_model_beats_baseline_on_validation_rmse": bool(
            validation_metrics[selected]["rmse"] < validation_metrics["historical_mean_baseline"]["rmse"]
        ),
        "untouched_test_metrics": test_metrics,
        "split_rule": "Each training label's target_end_date must be earlier than the next partition's start date.",
        "interpretation": "Forecast metrics do not establish that a portfolio strategy improves.",
    }
    return report, validation_predictions, test_predictions, selected


def fit_final_and_predict(
    frame: pd.DataFrame,
    model_name: str,
    horizon: dict[str, Any],
    prediction_date: pd.Timestamp | None = None,
):
    labeled = frame.dropna(subset=[TARGET, "target_end_date"])
    latest = (
        frame.sort_values(["date", "ticker"], kind="stable")
        .groupby("ticker", sort=True, as_index=False)
        .tail(1)
        .copy()
    )
    if labeled.empty or latest.empty:
        raise ValueError("No labeled training rows or latest feature rows are available.")
    columns = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    model = _make_model(model_name)
    model.fit(labeled[columns], labeled[TARGET])
    latest["expected_return"] = model.predict(latest[columns])
    latest["target_calendar_date"] = latest["date"] + _horizon_offset(horizon["value"], horizon["unit"])
    predictions = latest[["ticker", "date", "target_calendar_date", "expected_return"]].rename(
        columns={"date": "prediction_date"}
    )
    predictions["horizon_value"] = horizon["value"]
    predictions["horizon_unit"] = horizon["unit"]
    predictions["return_unit"] = "decimal simple return"
    return model, predictions.sort_values("ticker").reset_index(drop=True)


def _horizon_offset(value: int, unit: str) -> pd.DateOffset | pd.Timedelta:
    if unit == "day":
        return pd.Timedelta(days=value)
    if unit == "week":
        return pd.Timedelta(weeks=value)
    if unit == "month":
        return pd.DateOffset(months=value)
    return pd.DateOffset(years=value)


def run_ml_pipeline(
    workbook_path: str | Path,
    horizon_value: int,
    horizon_unit: str,
    include_model: bool = False,
) -> dict[str, Any]:
    """Callable entry point for the site: pass the client's selected calendar horizon."""
    frame, horizon = load_horizon_data(workbook_path, horizon_value, horizon_unit)
    report, validation_predictions, test_predictions, selected = compare_and_evaluate(frame, horizon)
    model, predictions = fit_final_and_predict(frame, selected, horizon)
    ranking = predictions.sort_values(
        ["expected_return", "ticker"], ascending=[False, True], kind="stable"
    ).reset_index(drop=True)
    ticker_vector = ranking["ticker"].tolist()
    expected_return_vector = ranking["expected_return"].to_numpy(dtype=float)
    expected_ticker_count = int(frame["ticker"].nunique())
    if len(ticker_vector) != expected_ticker_count or len(expected_return_vector) != expected_ticker_count:
        raise ValueError("Expected-return and ticker vectors must each contain one value per asset.")

    result = {
        "horizon": horizon,
        "selected_model": selected,
        "report": report,
        "predictions": predictions,
        "ranking": ranking[["ticker", "expected_return"]],
        "tickers_vector": ticker_vector,
        "expected_returns_vector": expected_return_vector,
        "validation_predictions": validation_predictions,
        "test_predictions": test_predictions,
    }
    if include_model:
        result["model"] = model
    return result


