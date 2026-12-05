
# =============================================================================
# PROJECT_FINANCE — FULL BACKEND INTEGRATION
# Team 3 Statistics + Team 4 Machine Learning + Team 5 Optimization
#
# Portfolio A: Statistical expected returns (mu_stat)
# Portfolio B: Machine-learning expected returns (mu_ml)
#
# Both portfolios use:
# - The same 112 assets and asset ordering
# - The same covariance matrix from Team 3
# - The same risk-aversion coefficient
# - The same Team 5 optimization model and constraints
# =============================================================================


# =============================================================================
# BLOCK 1 — IMPORTS
# =============================================================================

from pathlib import Path

import numpy as np
import pandas as pd

from src.statistics import compute_statistical_estimates
from ml_expected_returns import predict_expected_returns

from model import N_ASSETS, build_portfolio_model
from solver import solve_portfolio_model


# =============================================================================
# BLOCK 2 — PROJECT CONFIGURATION
# =============================================================================

BASE_DIR = Path(__file__).resolve().parents[2]

# Team 3 historical returns dataset
DATA_PATH = BASE_DIR / "data" / "processed" / "returns_daily.csv"

# Team 4 machine-learning dataset
ML_DATASET_PATH = (
    BASE_DIR / "team4_ml" / "data" / "portfolio_dataset.xlsx"
)

# Team 4 model cache and generated outputs
ML_OUTPUT_DIR = BASE_DIR / "ml_output"

# Shared portfolio configuration
HORIZON_DAYS = 20
COVARIANCE_METHOD = "sample"

# Temporary value for integration testing.
# This will later be replaced by the application input.
RISK_AVERSION = 1.0

# Number of assets expected by Team 3, Team 4 and Team 5
EXPECTED_N_ASSETS = N_ASSETS

# Team 4 model configuration
ML_FORCE_RETRAIN = False


# =============================================================================
# BLOCK 3 — LOAD TEAM 3 HISTORICAL RETURNS
# =============================================================================

def load_returns() -> pd.DataFrame:

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Returns file not found: {DATA_PATH}"
        )

    returns = pd.read_csv(
        DATA_PATH,
        parse_dates=["date"],
    )

    returns = returns.set_index("date")

    if returns.empty:
        raise ValueError(
            "The historical returns dataset is empty."
        )

    if not returns.index.is_unique:
        raise ValueError(
            "Duplicate dates found in historical returns."
        )

    if not returns.index.is_monotonic_increasing:
        raise ValueError(
            "Dates must be in chronological order."
        )

    if not returns.columns.is_unique:
        raise ValueError(
            "Duplicate asset identifiers found."
        )

    if returns.shape[1] != EXPECTED_N_ASSETS:
        raise ValueError(
            f"Expected {EXPECTED_N_ASSETS} assets, "
            f"found {returns.shape[1]}."
        )

    returns = returns.apply(
        pd.to_numeric,
        errors="raise",
    )

    if not np.all(
        np.isfinite(returns.to_numpy(dtype=float))
    ):
        raise ValueError(
            "Historical returns contain NaN or infinite values."
        )

    print("\n========== HISTORICAL DATA ==========")
    print(f"Observations: {len(returns)}")
    print(f"Number of assets: {returns.shape[1]}")
    print(f"First date: {returns.index.min().date()}")
    print(f"Last date: {returns.index.max().date()}")

    return returns


# =============================================================================
# BLOCK 4 — COMPUTE TEAM 3 STATISTICAL ESTIMATES
# =============================================================================

def calculate_statistics(
    returns: pd.DataFrame,
):

    estimates = compute_statistical_estimates(
        returns=returns,
        horizon_days=HORIZON_DAYS,
        window=None,
        method=COVARIANCE_METHOD,
    )

    print("\n========== TEAM 3 STATISTICS ==========")
    print(
        f"Horizon: {estimates.horizon_days} trading days"
    )
    print(f"Observations used: {estimates.n_obs}")
    print(f"Method: {estimates.method}")
    print(
        f"Expected returns shape: {estimates.mu_stat.shape}"
    )
    print(
        f"Covariance shape: {estimates.covariance.shape}"
    )

    return estimates


# =============================================================================
# BLOCK 5 — PREPARE TEAM 3 OPTIMIZATION INPUTS
# =============================================================================

def prepare_statistical_inputs(
    returns: pd.DataFrame,
    estimates,
):

    # The historical CSV column order is the canonical asset order.
    asset_ids = returns.columns.tolist()

    mu_stat = estimates.mu_stat.copy()
    Sigma = estimates.covariance.copy()

    if not mu_stat.index.is_unique:
        raise ValueError(
            "Duplicate identifiers in statistical expected returns."
        )

    if (
        not Sigma.index.is_unique
        or not Sigma.columns.is_unique
    ):
        raise ValueError(
            "Duplicate identifiers in covariance matrix."
        )

    expected_ids = set(asset_ids)

    if set(mu_stat.index) != expected_ids:
        raise ValueError(
            "Statistical expected-return assets "
            "do not match historical CSV assets."
        )

    if set(Sigma.index) != expected_ids:
        raise ValueError(
            "Covariance row identifiers do not match CSV assets."
        )

    if set(Sigma.columns) != expected_ids:
        raise ValueError(
            "Covariance column identifiers do not match CSV assets."
        )

    # Explicitly align all Team 3 outputs to canonical asset order.
    mu_stat = mu_stat.reindex(asset_ids)

    Sigma = Sigma.reindex(
        index=asset_ids,
        columns=asset_ids,
    )

    if mu_stat.isna().any():
        raise ValueError(
            "Missing statistical expected returns after alignment."
        )

    if Sigma.isna().any().any():
        raise ValueError(
            "Missing covariance values after alignment."
        )

    if not np.all(
        np.isfinite(mu_stat.to_numpy(dtype=float))
    ):
        raise ValueError(
            "Statistical expected returns contain invalid values."
        )

    if not np.all(
        np.isfinite(Sigma.to_numpy(dtype=float))
    ):
        raise ValueError(
            "Covariance matrix contains invalid values."
        )

    print("\n========== TEAM 3 OPTIMIZATION INPUTS ==========")
    print(f"Assets aligned: {len(asset_ids)}")
    print(f"Statistical expected returns: {mu_stat.shape}")
    print(f"Covariance matrix: {Sigma.shape}")
    print(f"Risk aversion: {RISK_AVERSION}")

    return mu_stat, Sigma, asset_ids


# =============================================================================
# BLOCK 6 — GENERATE TEAM 4 ML EXPECTED RETURNS
# =============================================================================

def calculate_ml_expected_returns(
    asset_ids: list,
) -> pd.Series:

    if not ML_DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Team 4 Excel dataset not found: {ML_DATASET_PATH}"
        )

    print("\n========== TEAM 4 MACHINE LEARNING ==========")

    print(
        f"Dataset: {ML_DATASET_PATH.name}"
    )

    print(
        f"Requested horizon: {HORIZON_DAYS} trading days"
    )

    print(
        f"Expected number of assets: {EXPECTED_N_ASSETS}"
    )

    # Call Team 4's public prediction function.
    ml_result = predict_expected_returns(
        dataset_path=ML_DATASET_PATH,
        horizon_days=HORIZON_DAYS,
        asset_ids=asset_ids,
        output_dir=ML_OUTPUT_DIR,
        expected_n_assets=EXPECTED_N_ASSETS,
        force_retrain=ML_FORCE_RETRAIN,
        write_outputs=True,
    )

    # Convert Team 4 predictions into a NumPy vector
    # following the exact canonical Team 3 asset order.
    mu_ml_array = ml_result.to_mu_vector(asset_ids)

    mu_ml_array = np.asarray(
        mu_ml_array,
        dtype=float,
    )

    # Validate the returned ML vector.
    if mu_ml_array.ndim != 1:
        raise ValueError(
            "Team 4 ML expected returns must be a one-dimensional vector."
        )

    if len(mu_ml_array) != EXPECTED_N_ASSETS:
        raise ValueError(
            f"Expected {EXPECTED_N_ASSETS} ML predictions, "
            f"received {len(mu_ml_array)}."
        )

    if not np.all(np.isfinite(mu_ml_array)):
        raise ValueError(
            "Team 4 ML expected returns contain NaN or infinite values."
        )

    # Convert to a labeled Series to preserve asset identities.
    mu_ml = pd.Series(
        mu_ml_array,
        index=asset_ids,
        name="mu_ml",
    )

    print("\nTEAM 4 PREDICTIONS:")
    print(f"Prediction date: {ml_result.prediction_date}")
    print(f"Horizon: {ml_result.horizon_days} trading days")
    print(f"Number of predictions: {len(mu_ml)}")
    print(f"Expected returns shape: {mu_ml.shape}")

    if ml_result.metadata:
        print(
            f"Selected model: "
            f"{ml_result.metadata.get('selected_model', 'See metadata')}"
        )

    if ml_result.warnings:
        print("\nTeam 4 warnings:")

        for warning in ml_result.warnings:
            print(f"  WARNING: {warning}")

    print("\nSample ML expected returns:")

    print(
        mu_ml.head(10).to_string(
            float_format=lambda value: f"{value:.6f}"
        )
    )

    return mu_ml


# =============================================================================
# BLOCK 7 — VALIDATE AND ALIGN BOTH PORTFOLIO INPUTS
# =============================================================================

def prepare_both_portfolio_inputs(
    mu_stat: pd.Series,
    mu_ml: pd.Series,
    Sigma: pd.DataFrame,
    asset_ids: list,
):

    expected_ids = set(asset_ids)

    if set(mu_stat.index) != expected_ids:
        raise ValueError(
            "Statistical expected-return asset identifiers are inconsistent."
        )

    if set(mu_ml.index) != expected_ids:
        raise ValueError(
            "ML expected-return asset identifiers are inconsistent."
        )

    # Explicit alignment to the same asset order.
    mu_stat = mu_stat.reindex(asset_ids)
    mu_ml = mu_ml.reindex(asset_ids)

    Sigma = Sigma.reindex(
        index=asset_ids,
        columns=asset_ids,
    )

    # Validate the final optimization inputs.
    for name, vector in [
        ("mu_stat", mu_stat),
        ("mu_ml", mu_ml),
    ]:

        if vector.isna().any():
            raise ValueError(
                f"{name} contains missing values."
            )

        if not np.all(
            np.isfinite(vector.to_numpy(dtype=float))
        ):
            raise ValueError(
                f"{name} contains invalid values."
            )

    if Sigma.isna().any().any():
        raise ValueError(
            "Sigma contains missing values."
        )

    if not np.all(
        np.isfinite(Sigma.to_numpy(dtype=float))
    ):
        raise ValueError(
            "Sigma contains invalid values."
        )

    if not np.allclose(
        Sigma.to_numpy(dtype=float),
        Sigma.to_numpy(dtype=float).T,
        rtol=1e-7,
        atol=1e-10,
    ):
        raise ValueError(
            "Covariance matrix is not symmetric."
        )

    print("\n========== FINAL OPTIMIZATION INPUTS ==========")
    print(f"Number of assets: {len(asset_ids)}")
    print(f"Portfolio A expected returns: {mu_stat.shape}")
    print(f"Portfolio B expected returns: {mu_ml.shape}")
    print(f"Shared covariance matrix: {Sigma.shape}")
    print(f"Shared risk aversion: {RISK_AVERSION}")

    return mu_stat, mu_ml, Sigma


# =============================================================================
# BLOCK 8 — GENERIC TEAM 5 PORTFOLIO OPTIMIZATION
# =============================================================================

def optimize_portfolio(
    expected_returns: pd.Series,
    Sigma: pd.DataFrame,
    asset_ids: list,
    portfolio_name: str,
    methodology: str,
):

    # Build the existing Team 5 mathematical model.
    mdl, weights, selected, lam = build_portfolio_model(
        expected_returns=expected_returns.to_numpy(dtype=float),
        covariance_matrix=Sigma.to_numpy(dtype=float),
        risk_aversion=RISK_AVERSION,
        asset_ids=asset_ids,
        covariance_asset_ids=asset_ids,
    )

    try:

        # Solve the optimization model using Team 5's solver.
        result = solve_portfolio_model(
            model=mdl,
            weights=weights,
            selected=selected,
            expected_returns=expected_returns.to_numpy(dtype=float),
            covariance_matrix=Sigma.to_numpy(dtype=float),
            risk_aversion=lam,
            portfolio_name=portfolio_name,
            methodology=methodology,
            asset_ids=asset_ids,
        )

    finally:

        # Always release CPLEX resources.
        mdl.end()

    return result


# =============================================================================
# BLOCK 9 — OPTIMIZE PORTFOLIO A AND PORTFOLIO B
# =============================================================================

def optimize_both_portfolios(
    mu_stat: pd.Series,
    mu_ml: pd.Series,
    Sigma: pd.DataFrame,
    asset_ids: list,
):

    print("\n========================================")
    print(" TEAM 5 — PORTFOLIO A OPTIMIZATION")
    print(" Statistical expected returns")
    print("========================================")

    portfolio_a = optimize_portfolio(
        expected_returns=mu_stat,
        Sigma=Sigma,
        asset_ids=asset_ids,
        portfolio_name="A_STATISTICAL",
        methodology="Team 3 statistical expected returns",
    )

    print("\n========================================")
    print(" TEAM 5 — PORTFOLIO B OPTIMIZATION")
    print(" Machine-learning expected returns")
    print("========================================")

    portfolio_b = optimize_portfolio(
        expected_returns=mu_ml,
        Sigma=Sigma,
        asset_ids=asset_ids,
        portfolio_name="B_MACHINE_LEARNING",
        methodology="Team 4 machine-learning expected returns",
    )

    return portfolio_a, portfolio_b


# =============================================================================
# BLOCK 10 — DISPLAY INDIVIDUAL PORTFOLIO RESULTS
# =============================================================================

def display_portfolio_results(
    result,
    portfolio_title: str,
):

    print("\n")
    print("=" * 65)
    print(f" {portfolio_title}")
    print("=" * 65)

    print(f"Status: {result.status.value}")
    print(f"Usable solution: {result.usable}")
    print(f"Optimality proven: {result.optimality_proven}")

    if result.error:
        print(f"\nError: {result.error}")

    if result.usable:

        print(f"\nSelected assets: {result.n_selected}")

        print("\nPortfolio composition:")

        for asset, weight in zip(
            result.selected_asset_ids,
            result.selected_weights,
        ):
            print(
                f"{asset:10s} {weight * 100:8.3f}%"
            )

        print("\nFinancial metrics:")

        print(
            f"Expected return ({HORIZON_DAYS} days): "
            f"{result.expected_return:.6f}"
        )

        print(
            f"Variance:                  {result.variance:.8f}"
        )

        print(
            f"Volatility:                {result.volatility:.6f}"
        )

        print(
            f"Objective value:           {result.objective_value:.8f}"
        )

        print(
            f"Solve time:                "
            f"{result.solve_time_seconds:.4f} seconds"
        )

    if result.validation is not None:

        print("\nPost-solve checks:")

        print(
            f"Passed: {result.validation['passed']}"
        )

        for check, passed in result.validation["checks"].items():

            print(
                f"  {check}: {'PASS' if passed else 'FAIL'}"
            )


# =============================================================================
# BLOCK 11 — COMPARE PORTFOLIO A AND PORTFOLIO B
# =============================================================================

def compare_portfolios(
    portfolio_a,
    portfolio_b,
):

    print("\n")
    print("=" * 75)
    print(" PORTFOLIO A VS PORTFOLIO B — COMPARISON")
    print("=" * 75)

    if not portfolio_a.usable or not portfolio_b.usable:

        print(
            "\nComparison unavailable: "
            "at least one portfolio has no usable solution."
        )

        if not portfolio_a.usable:
            print("Portfolio A does not have a usable solution.")

        if not portfolio_b.usable:
            print("Portfolio B does not have a usable solution.")

        return

    comparison_data = {
        "Metric": [
            "Expected return",
            "Variance",
            "Volatility",
            "Objective value",
            "Selected assets",
            "Solve time (seconds)",
        ],

        "Portfolio A - Statistical": [
            portfolio_a.expected_return,
            portfolio_a.variance,
            portfolio_a.volatility,
            portfolio_a.objective_value,
            portfolio_a.n_selected,
            portfolio_a.solve_time_seconds,
        ],

        "Portfolio B - ML": [
            portfolio_b.expected_return,
            portfolio_b.variance,
            portfolio_b.volatility,
            portfolio_b.objective_value,
            portfolio_b.n_selected,
            portfolio_b.solve_time_seconds,
        ],
    }

    comparison_df = pd.DataFrame(
        comparison_data
    ).set_index("Metric")

    print(
        comparison_df.to_string(
            float_format=lambda value: f"{value:.8f}"
        )
    )

    print("\n========== PORTFOLIO DIFFERENCES ==========")

    print(
        "Expected return difference (B - A): "
        f"{portfolio_b.expected_return - portfolio_a.expected_return:.8f}"
    )

    print(
        "Variance difference (B - A): "
        f"{portfolio_b.variance - portfolio_a.variance:.8f}"
    )

    print(
        "Volatility difference (B - A): "
        f"{portfolio_b.volatility - portfolio_a.volatility:.8f}"
    )


# =============================================================================
# BLOCK 12 — MAIN APPLICATION FLOW
# =============================================================================

def main():

    print("\n")
    print("=" * 75)
    print(" PROJECT_FINANCE — FULL BACKEND INTEGRATION")
    print(" TEAM 3 + TEAM 4 + TEAM 5")
    print("=" * 75)

    # -------------------------------------------------------------------------
    # 1. Load Team 3 historical returns
    # -------------------------------------------------------------------------

    returns = load_returns()

    # -------------------------------------------------------------------------
    # 2. Calculate Team 3 statistical estimates
    # -------------------------------------------------------------------------

    estimates = calculate_statistics(
        returns
    )

    # -------------------------------------------------------------------------
    # 3. Prepare statistical expected returns and covariance matrix
    # -------------------------------------------------------------------------

    mu_stat, Sigma, asset_ids = prepare_statistical_inputs(
        returns,
        estimates,
    )

    # -------------------------------------------------------------------------
    # 4. Generate Team 4 machine-learning expected returns
    # -------------------------------------------------------------------------

    mu_ml = calculate_ml_expected_returns(
        asset_ids=asset_ids,
    )

    # -------------------------------------------------------------------------
    # 5. Validate and align both portfolios' inputs
    # -------------------------------------------------------------------------

    mu_stat, mu_ml, Sigma = prepare_both_portfolio_inputs(
        mu_stat=mu_stat,
        mu_ml=mu_ml,
        Sigma=Sigma,
        asset_ids=asset_ids,
    )

    # -------------------------------------------------------------------------
    # 6. Optimize Portfolio A and Portfolio B using Team 5
    # -------------------------------------------------------------------------

    portfolio_a, portfolio_b = optimize_both_portfolios(
        mu_stat=mu_stat,
        mu_ml=mu_ml,
        Sigma=Sigma,
        asset_ids=asset_ids,
    )

    # -------------------------------------------------------------------------
    # 7. Display Portfolio A results
    # -------------------------------------------------------------------------

    display_portfolio_results(
        result=portfolio_a,
        portfolio_title="PORTFOLIO A — STATISTICAL",
    )

    # -------------------------------------------------------------------------
    # 8. Display Portfolio B results
    # -------------------------------------------------------------------------

    display_portfolio_results(
        result=portfolio_b,
        portfolio_title="PORTFOLIO B — MACHINE LEARNING",
    )

    # -------------------------------------------------------------------------
    # 9. Compare the two portfolios
    # -------------------------------------------------------------------------

    compare_portfolios(
        portfolio_a,
        portfolio_b,
    )

    print("\n")
    print("=" * 75)
    print(" FULL INTEGRATION EXECUTION FINISHED")
    print("=" * 75)

    return {
        "portfolio_a": portfolio_a,
        "portfolio_b": portfolio_b,
        "mu_stat": mu_stat,
        "mu_ml": mu_ml,
        "covariance": Sigma,
        "asset_ids": asset_ids,
    }


# =============================================================================
# BLOCK 13 — APPLICATION ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    results = main()


# =============================================================================
# BLOCK 14 — FRONTEND INTEGRATION LAYER (ADDITIVE)
#
# Everything above this line is the original, unmodified integration.
# This block only ADDS functions that let the Streamlit frontend call the
# existing blocks with a user-selected horizon and risk aversion.
#
# It does not change any financial calculation, validation, constant, print
# statement or return structure above.  The original functions read the
# module-level constants HORIZON_DAYS and RISK_AVERSION, so the wrapper below
# sets them for the duration of one run (under a lock) and restores them
# afterwards.  Both portfolios therefore always share the same horizon, the
# same risk aversion, the same Sigma and the same Team 5 model.
# =============================================================================

import contextlib
import hashlib
import json
import threading

import comparaison as _comparaison
from ml_expected_returns import MLConfig, get_supported_horizon_range


UNIVERSE_PATH = BASE_DIR / "data" / "processed" / "universe.csv"
ML_METADATA_PATH = ML_OUTPUT_DIR / "model_metadata.json"

# Only one pipeline run may change the module-level parameters at a time.
_PIPELINE_LOCK = threading.Lock()


class FrontendPipelineError(RuntimeError):
    """A pipeline stage failed.  `stage` names it; `__cause__` holds the original."""

    def __init__(self, stage: str, original: Exception):
        super().__init__(f"{stage}: {type(original).__name__}: {original}")
        self.stage = stage
        self.original = original


def get_supported_horizons() -> dict:
    """Horizons the ML module supports for the existing dataset (trading days).

    Returns {"min": int, "max": int, "validated": [int, ...]} where "validated"
    are the horizons Team 4 validates individually (training grid + the
    interpolation grid), restricted to the supported range.
    """

    if not ML_DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Team 4 Excel dataset not found: {ML_DATASET_PATH}"
        )

    config = MLConfig()

    h_min, h_max = get_supported_horizon_range(
        ML_DATASET_PATH,
        config,
    )

    validated = sorted(
        h
        for h in set(config.train_horizons) | set(config.interp_horizons)
        if h_min <= h <= h_max
    )

    return {
        "min": int(h_min),
        "max": int(h_max),
        "validated": [int(h) for h in validated],
    }


def load_universe_metadata() -> pd.DataFrame:
    """Display metadata (sector, role, data source) indexed by ticker."""

    if not UNIVERSE_PATH.exists():
        raise FileNotFoundError(
            f"Universe file not found: {UNIVERSE_PATH}"
        )

    universe = pd.read_csv(UNIVERSE_PATH)

    return universe.set_index("ticker")


@contextlib.contextmanager
def _pipeline_parameters(horizon_days: int, risk_aversion: float):
    """Temporarily set the module-level parameters read by Blocks 4-9."""

    global HORIZON_DAYS, RISK_AVERSION

    previous = (HORIZON_DAYS, RISK_AVERSION)

    HORIZON_DAYS = horizon_days
    RISK_AVERSION = risk_aversion

    try:
        yield
    finally:
        HORIZON_DAYS, RISK_AVERSION = previous


def _notify(progress, fraction: float, message: str) -> None:

    if progress is not None:
        progress(fraction, message)


def _read_ml_metadata(horizon_days: int) -> dict:
    """Team 4 metadata written by the existing call (write_outputs=True)."""

    info = {
        "available": False,
        "metadata": {},
        "warnings": [],
        "note": None,
    }

    if not ML_METADATA_PATH.exists():
        info["note"] = "Team 4 metadata file was not found."
        return info

    try:
        with open(ML_METADATA_PATH, "r", encoding="utf-8") as handle:
            metadata = json.load(handle)
    except (OSError, ValueError) as exc:
        info["note"] = f"Team 4 metadata could not be read ({type(exc).__name__})."
        return info

    if int(metadata.get("prediction_horizon_trading_days", -1)) != int(horizon_days):
        info["note"] = (
            "Team 4 metadata does not match the requested horizon "
            "and was ignored."
        )
        return info

    info["available"] = True
    info["metadata"] = metadata
    info["warnings"] = [str(w) for w in metadata.get("warnings", [])]

    return info


def run_frontend_pipeline(
    horizon_days: int,
    risk_aversion: float,
    progress=None,
) -> dict:
    """Run the existing Team 3 + Team 4 + Team 5 integration for the frontend.

    Calls the original functions of Blocks 3-9 in their original order.  The
    only differences from main() are:
      * horizon and risk aversion come from the caller;
      * the two portfolios are optimized by two calls to the existing
        optimize_portfolio() (same arguments as optimize_both_portfolios()),
        so that a failure of one portfolio does not discard the other;
      * Team 4's metadata and warnings are collected from its output file.

    progress : optional callable(fraction: float, message: str).

    Raises FrontendPipelineError for failures before optimization; failures
    of an individual portfolio are reported in the "errors" entry instead.
    """

    if isinstance(horizon_days, bool) or not isinstance(horizon_days, (int, np.integer)):
        raise ValueError("horizon_days must be an integer number of trading days.")

    if (
        isinstance(risk_aversion, bool)
        or not isinstance(risk_aversion, (int, float, np.integer, np.floating))
        or not np.isfinite(risk_aversion)
        or risk_aversion < 0
    ):
        raise ValueError("risk_aversion must be a finite, non-negative number.")

    horizon_days = int(horizon_days)
    risk_aversion = float(risk_aversion)

    stage = "initialisation"

    with _PIPELINE_LOCK, _pipeline_parameters(horizon_days, risk_aversion):

        try:
            stage = "Historical data"
            _notify(progress, 0.05, "Loading historical returns")
            returns = load_returns()

            stage = "Team 3 statistics"
            _notify(progress, 0.15, "Estimating statistical returns and covariance")
            estimates = calculate_statistics(returns)

            mu_stat, Sigma, asset_ids = prepare_statistical_inputs(
                returns,
                estimates,
            )

            stage = "Team 4 machine learning"
            _notify(
                progress,
                0.30,
                "Predicting machine-learning returns (the first run may train a model)",
            )
            mu_ml = calculate_ml_expected_returns(
                asset_ids=asset_ids,
            )

            stage = "Input alignment"
            _notify(progress, 0.60, "Aligning both portfolios' inputs")
            mu_stat, mu_ml, Sigma = prepare_both_portfolio_inputs(
                mu_stat=mu_stat,
                mu_ml=mu_ml,
                Sigma=Sigma,
                asset_ids=asset_ids,
            )

        except Exception as exc:
            raise FrontendPipelineError(stage, exc) from exc

        portfolios = {}
        errors = {"portfolio_a": None, "portfolio_b": None}

        runs = (
            (
                "portfolio_a",
                mu_stat,
                "A_STATISTICAL",
                "Team 3 statistical expected returns",
                0.65,
                "Optimizing Portfolio A (statistical)",
            ),
            (
                "portfolio_b",
                mu_ml,
                "B_MACHINE_LEARNING",
                "Team 4 machine-learning expected returns",
                0.82,
                "Optimizing Portfolio B (machine learning)",
            ),
        )

        for key, expected_returns, name, methodology, fraction, message in runs:

            _notify(progress, fraction, message)

            try:
                portfolios[key] = optimize_portfolio(
                    expected_returns=expected_returns,
                    Sigma=Sigma,
                    asset_ids=asset_ids,
                    portfolio_name=name,
                    methodology=methodology,
                )
            except Exception as exc:
                portfolios[key] = None
                errors[key] = f"{type(exc).__name__}: {exc}"

        ml_info = _read_ml_metadata(horizon_days)

    _notify(progress, 1.0, "Optimization finished")

    usable = [
        bool(portfolios[k] is not None and portfolios[k].usable)
        for k in ("portfolio_a", "portfolio_b")
    ]

    if all(usable):
        status = "COMPLETE"
    elif any(usable):
        status = "PARTIAL"
    else:
        status = "FAILED"

    return {
        "status": status,
        "horizon_days": horizon_days,
        "risk_aversion": risk_aversion,
        "portfolio_a": portfolios["portfolio_a"],
        "portfolio_b": portfolios["portfolio_b"],
        "errors": errors,
        "mu_stat": mu_stat,
        "mu_ml": mu_ml,
        "covariance": Sigma,
        "covariance_sha256": hashlib.sha256(
            np.ascontiguousarray(Sigma.to_numpy(dtype=float)).tobytes()
        ).hexdigest(),
        "asset_ids": asset_ids,
        "returns": returns,
        "statistics": {
            "n_obs": int(estimates.n_obs),
            "start": estimates.start,
            "end": estimates.end,
            "method": estimates.method,
            "horizon_days": int(estimates.horizon_days),
        },
        "ml": ml_info,
    }


def run_frontend_comparison(
    pipeline_result: dict,
    evaluation_days=None,
    risk_free_rate_annual: float = 0.0,
):
    """Call the existing comparaison.compare_portfolios on a pipeline result.

    evaluation_days : evaluate only the last N daily observations
                      (None = the whole history).
    The training cut-offs passed to comparaison are the real ones: Team 3 and
    the covariance use the whole history, and Team 4 predicts at its reported
    prediction date.  comparaison therefore reports the evaluation as NOT
    out-of-sample, which is the truth for this dataset.

    Returns a comparaison.PerformanceComparison.
    """

    portfolio_a = pipeline_result.get("portfolio_a")
    portfolio_b = pipeline_result.get("portfolio_b")

    if (
        portfolio_a is None
        or portfolio_b is None
        or not portfolio_a.usable
        or not portfolio_b.usable
    ):
        raise ValueError(
            "Comparison unavailable: both portfolios need a usable solution."
        )

    returns = pipeline_result["returns"]
    universe = load_universe_metadata()

    role = universe["role"].astype(str).str.strip().str.lower()
    source = universe["data_source"].astype(str).str.strip().str.upper()

    historical = _comparaison.HistoricalReturns(
        returns=returns,
        frequency="daily",
        benchmark_tickers=tuple(universe.index[role == "benchmark"].astype(str)),
        synthetic_tickers=tuple(
            universe.index[source.str.startswith("SYNTHETIC")].astype(str)
        ),
        universe_metadata_supplied=True,
        source=DATA_PATH.name,
        notes=[_comparaison.SURVIVORSHIP_NOTE],
    )

    evaluation_start = None

    if evaluation_days is not None and int(evaluation_days) < len(returns):
        evaluation_start = returns.index[-int(evaluation_days)]

    statistics = pipeline_result["statistics"]
    ml_metadata = pipeline_result["ml"].get("metadata", {})

    prediction_date = ml_metadata.get("prediction_date")

    config = _comparaison.ComparisonConfig(
        frequency="daily",
        annualize=True,
        risk_free_rate_annual=float(risk_free_rate_annual),
        evaluation_start=evaluation_start,
        training_end_stat=statistics["end"],
        training_end_ml=(
            pd.Timestamp(prediction_date) if prediction_date else None
        ),
        training_end_covariance=statistics["end"],
    )

    return _comparaison.compare_portfolios(
        portfolio_a,
        portfolio_b,
        historical,
        config=config,
        asset_ids=pipeline_result["asset_ids"],
    )
