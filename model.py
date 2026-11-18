
# ==============================================================
# 1. IMPORT LIBRARIES
# ==============================================================

import numpy as np

from docplex.mp.model import Model


# ==============================================================
# 2. PROJECT CONSTANTS
# ==============================================================

# Number of assets in the investment universe.
N_ASSETS = 112

# Cardinality constraints.
# These are fixed project constraints, not investor inputs.
MIN_ASSETS = 5
MAX_ASSETS = 10

# Numerical tolerance used for matrix validation.
NUMERICAL_TOLERANCE = 1e-8


# ==============================================================
# 3. RISK TOLERANCE CONFIGURATION
# ==============================================================

# We assume the application will provide a numerical risk
# tolerance score between 1 and 10.
#
# 1  = Very conservative investor.
# 10 = Very aggressive investor.
#
# IMPORTANT:
# These two lambda values MUST be calibrated before running
# the optimization.
#
# Low risk tolerance -> High risk aversion.
# High risk tolerance -> Low risk aversion.
#
# Do not choose these values arbitrarily. Their scale depends
# on the units and time horizon of mu and Sigma.

LAMBDA_AT_LOW_TOLERANCE = None
LAMBDA_AT_HIGH_TOLERANCE = None


def convert_risk_tolerance_to_lambda(risk_tolerance):
    """
    Convert the investor's risk tolerance into the
    mathematical risk-aversion coefficient lambda.

    Parameters
    ----------
    risk_tolerance : int or float
        Investor risk tolerance, between 1 and 10.

    Returns
    -------
    float
        Risk-aversion coefficient lambda.

    Interpretation
    --------------
    Low risk tolerance  -> High lambda.
    High risk tolerance -> Low lambda.
    """

    # Check that risk tolerance is numerical.
    if isinstance(risk_tolerance, (bool, np.bool_)):
        raise ValueError("Risk tolerance must be a number from 1 to 10.")

    try:
        risk_tolerance = float(risk_tolerance)
    except (TypeError, ValueError):
        raise ValueError("Risk tolerance must be a number from 1 to 10.")

    # Check the allowed range.
    if not np.isfinite(risk_tolerance):
        raise ValueError("Risk tolerance must be finite.")

    if not 1 <= risk_tolerance <= 10:
        raise ValueError("Risk tolerance must be between 1 and 10.")

    # Check that lambda calibration has been completed.
    if (
        LAMBDA_AT_LOW_TOLERANCE is None
        or LAMBDA_AT_HIGH_TOLERANCE is None
    ):
        raise ValueError(
            "Lambda calibration is not configured yet. "
            "Set LAMBDA_AT_LOW_TOLERANCE and "
            "LAMBDA_AT_HIGH_TOLERANCE after calibrating "
            "the risk-aversion scale."
        )

    lambda_high = float(LAMBDA_AT_LOW_TOLERANCE)
    lambda_low = float(LAMBDA_AT_HIGH_TOLERANCE)

    if (
        not np.isfinite(lambda_high)
        or not np.isfinite(lambda_low)
        or lambda_high < 0
        or lambda_low < 0
    ):
        raise ValueError("Lambda configuration must be finite and non-negative.")

    if lambda_high < lambda_low:
        raise ValueError(
            "Lambda at low risk tolerance must be greater than "
            "or equal to lambda at high risk tolerance."
        )

    # Linear interpolation:
    # Risk tolerance = 1  -> lambda_high
    # Risk tolerance = 10 -> lambda_low

    proportion = (risk_tolerance - 1) / 9

    risk_aversion = (
        lambda_high
        - proportion * (lambda_high - lambda_low)
    )

    return risk_aversion


# ==============================================================
# 4. INPUT VALIDATION AND PREPARATION
# ==============================================================

def validate_inputs(
    expected_returns,
    covariance_matrix,
    risk_tolerance,
    lower_bounds,
    upper_bounds,
    asset_ids=None,
    covariance_asset_ids=None
):
    """
    Validate all inputs before constructing the optimization
    model.

    Parameters
    ----------
    expected_returns : array-like
        Expected return of each asset.
        Can be mu_stat OR mu_ml.

    covariance_matrix : array-like
        112 x 112 covariance matrix.

    risk_tolerance : int or float
        Investor risk tolerance, between 1 and 10.

    lower_bounds : float or array-like
        Minimum weight allowed for each selected asset.

    upper_bounds : float or array-like
        Maximum weight allowed for each selected asset.

    asset_ids : optional
        Asset identifiers in the expected-return vector order.

    covariance_asset_ids : optional
        Asset identifiers in the covariance matrix order.

    Returns
    -------
    mu, sigma, lambda_value, lower, upper
        Validated inputs ready for model construction.
    """

    # ----------------------------------------------------------
    # 4.1 Convert input data into NumPy arrays
    # ----------------------------------------------------------

    mu = np.asarray(expected_returns, dtype=float)

    sigma = np.asarray(covariance_matrix, dtype=float)

    # ----------------------------------------------------------
    # 4.2 Validate expected returns
    # ----------------------------------------------------------

    if mu.shape != (N_ASSETS,):
        raise ValueError(
            f"Expected returns must have exactly {N_ASSETS} values. "
            f"Received shape: {mu.shape}"
        )

    if not np.all(np.isfinite(mu)):
        raise ValueError(
            "Expected returns contain missing or infinite values."
        )

    # ----------------------------------------------------------
    # 4.3 Validate covariance matrix dimensions
    # ----------------------------------------------------------

    if sigma.shape != (N_ASSETS, N_ASSETS):
        raise ValueError(
            f"Covariance matrix must have shape "
            f"({N_ASSETS}, {N_ASSETS}). "
            f"Received shape: {sigma.shape}"
        )

    if not np.all(np.isfinite(sigma)):
        raise ValueError(
            "Covariance matrix contains missing or infinite values."
        )

    # ----------------------------------------------------------
    # 4.4 Validate risk tolerance and calculate lambda
    # ----------------------------------------------------------

    risk_aversion = convert_risk_tolerance_to_lambda(
        risk_tolerance
    )

    # ----------------------------------------------------------
    # 4.5 Prepare lower and upper weight bounds
    # ----------------------------------------------------------

    lower = np.asarray(lower_bounds, dtype=float)

    upper = np.asarray(upper_bounds, dtype=float)

    # A single value can be supplied for all assets.
    # Otherwise, one value is required for each asset.

    if lower.ndim == 0:
        lower = np.full(N_ASSETS, float(lower))

    if upper.ndim == 0:
        upper = np.full(N_ASSETS, float(upper))

    if lower.shape != (N_ASSETS,):
        raise ValueError(
            "Lower bounds must be one value or a vector "
            "containing 112 values."
        )

    if upper.shape != (N_ASSETS,):
        raise ValueError(
            "Upper bounds must be one value or a vector "
            "containing 112 values."
        )

    if not np.all(np.isfinite(lower)):
        raise ValueError("Lower bounds contain invalid values.")

    if not np.all(np.isfinite(upper)):
        raise ValueError("Upper bounds contain invalid values.")

    # The minimum weight must be strictly positive.
    # Otherwise, an asset could be counted as selected
    # while receiving zero investment.

    if np.any(lower <= 0):
        raise ValueError(
            "Every lower weight bound must be strictly positive."
        )

    if np.any(upper <= 0) or np.any(upper > 1):
        raise ValueError(
            "Every upper weight bound must be greater than 0 "
            "and at most 1."
        )

    if np.any(lower > upper):
        raise ValueError(
            "A lower weight bound cannot exceed its upper bound."
        )

    # ----------------------------------------------------------
    # 4.6 Validate covariance matrix symmetry
    # ----------------------------------------------------------

    if not np.allclose(
        sigma,
        sigma.T,
        atol=NUMERICAL_TOLERANCE
    ):
        raise ValueError(
            "Covariance matrix must be symmetric."
        )

    # ----------------------------------------------------------
    # 4.7 Validate positive semidefiniteness
    # ----------------------------------------------------------

    eigenvalues = np.linalg.eigvalsh(sigma)

    if np.min(eigenvalues) < -NUMERICAL_TOLERANCE:
        raise ValueError(
            "Covariance matrix is not positive semidefinite. "
            "Check the covariance estimation process."
        )

    # ----------------------------------------------------------
    # 4.8 Validate asset ordering
    # ----------------------------------------------------------

    # The order of assets in mu must correspond exactly to
    # the order of rows and columns in Sigma.

    if asset_ids is not None and covariance_asset_ids is not None:

        if list(asset_ids) != list(covariance_asset_ids):
            raise ValueError(
                "Asset ordering mismatch: expected-return data "
                "and covariance matrix do not have the same order."
            )

    # ----------------------------------------------------------
    # 4.9 Return validated data
    # ----------------------------------------------------------

    return mu, sigma, risk_aversion, lower, upper


# ==============================================================
# 5. MAIN FUNCTION: BUILD THE PORTFOLIO OPTIMIZATION MODEL
# ==============================================================

def build_portfolio_model(
    expected_returns,
    covariance_matrix,
    risk_tolerance,
    lower_bounds,
    upper_bounds,
    asset_ids=None,
    covariance_asset_ids=None
):
    """
    Construct the cardinality-constrained Markowitz MIQP.

    Parameters
    ----------
    expected_returns : array-like
        Statistical expected returns (mu_stat) OR
        ML expected returns (mu_ml).

    covariance_matrix : array-like
        Shared covariance matrix Sigma.

    risk_tolerance : int or float
        Investor risk tolerance, between 1 and 10.

    lower_bounds : float or array-like
        Minimum permitted weight for selected assets.

    upper_bounds : float or array-like
        Maximum permitted weight for selected assets.

    asset_ids : optional
        Asset identifiers matching expected_returns.

    covariance_asset_ids : optional
        Asset identifiers matching covariance_matrix.

    Returns
    -------
    model : DOcplex Model
        Mathematical optimization model.

    weights : list
        Continuous decision variables w_i.

    selected : list
        Binary decision variables z_i.

    risk_aversion : float
        Calculated lambda value.
    """

    # ==========================================================
    # 5.1 VALIDATE AND PREPARE INPUTS
    # ==========================================================

    mu, sigma, risk_aversion, lower, upper = validate_inputs(
        expected_returns=expected_returns,
        covariance_matrix=covariance_matrix,
        risk_tolerance=risk_tolerance,
        lower_bounds=lower_bounds,
        upper_bounds=upper_bounds,
        asset_ids=asset_ids,
        covariance_asset_ids=covariance_asset_ids
    )

    # ==========================================================
    # 5.2 CREATE THE CPLEX MODEL
    # ==========================================================

    model = Model(
        name="Team5_Cardinality_Constrained_Markowitz"
    )

    # ==========================================================
    # 5.3 DEFINE DECISION VARIABLES
    # ==========================================================

    # Continuous decision variables:
    #
    # weights[i] represents the proportion of capital invested
    # in asset i.
    #
    # Each weight is non-negative and cannot exceed its
    # corresponding upper bound.

    weights = [
        model.continuous_var(
            lb=0,
            ub=float(upper[i]),
            name=f"w_{i}"
        )
        for i in range(N_ASSETS)
    ]

    # Binary decision variables:
    #
    # selected[i] = 1 -> Asset i is selected.
    # selected[i] = 0 -> Asset i is not selected.

    selected = [
        model.binary_var(
            name=f"z_{i}"
        )
        for i in range(N_ASSETS)
    ]

    # ==========================================================
    # 5.4 DEFINE THE EXPECTED PORTFOLIO RETURN
    # ==========================================================

    # Mathematical expression:
    #
    # E(Rp) = sum(mu_i * w_i)
    #
    # mu_i = expected return of asset i.
    # w_i  = portfolio weight of asset i.

    expected_portfolio_return = model.sum(
        float(mu[i]) * weights[i]
        for i in range(N_ASSETS)
    )

    # ==========================================================
    # 5.5 DEFINE THE PORTFOLIO VARIANCE
    # ==========================================================

    # Mathematical expression:
    #
    # Var(Rp) = w.T * Sigma * w
    #
    # This is equivalent to:
    #
    # sum(sum(w_i * Sigma_ij * w_j))
    #
    # No separate variance vector is necessary.
    # Individual variances are already on the diagonal
    # of the covariance matrix.

    portfolio_variance = model.sum(
        float(sigma[i, j]) * weights[i] * weights[j]
        for i in range(N_ASSETS)
        for j in range(N_ASSETS)
    )

    # ==========================================================
    # 5.6 DEFINE THE MARKOWITZ OBJECTIVE FUNCTION
    # ==========================================================

    # Mathematical objective:
    #
    # Maximize:
    #
    # E(Rp) - lambda * Var(Rp)
    #
    # lambda is determined by investor risk tolerance.

    objective_function = (
        expected_portfolio_return
        - risk_aversion * portfolio_variance
    )

    model.maximize(objective_function)

    # ==========================================================
    # 5.7 ADD PORTFOLIO CONSTRAINTS
    # ==============================================================

    # ----------------------------------------------------------
    # Constraint 1: Fully invested portfolio
    # ----------------------------------------------------------

    # Sum of all weights must equal 1.
    #
    # The investor's entire available capital is allocated.

    model.add_constraint(
        model.sum(weights) == 1,
        ctname="fully_invested"
    )

    # ----------------------------------------------------------
    # Constraint 2: Link weights to binary selection variables
    # ----------------------------------------------------------

    # For each asset:
    #
    # lower_i * z_i <= w_i <= upper_i * z_i
    #
    # If z_i = 0:
    #     w_i = 0
    #
    # If z_i = 1:
    #     lower_i <= w_i <= upper_i

    for i in range(N_ASSETS):

        # Minimum weight constraint.
        model.add_constraint(
            weights[i] >= float(lower[i]) * selected[i],
            ctname=f"minimum_weight_{i}"
        )

        # Maximum weight constraint.
        model.add_constraint(
            weights[i] <= float(upper[i]) * selected[i],
            ctname=f"maximum_weight_{i}"
        )

    # ----------------------------------------------------------
    # Constraint 3: Minimum number of selected assets
    # ----------------------------------------------------------

    model.add_constraint(
        model.sum(selected) >= MIN_ASSETS,
        ctname="minimum_cardinality"
    )

    # ----------------------------------------------------------
    # Constraint 4: Maximum number of selected assets
    # ----------------------------------------------------------

    model.add_constraint(
        model.sum(selected) <= MAX_ASSETS,
        ctname="maximum_cardinality"
    )

    # ==========================================================
    # 5.8 RETURN THE MODEL AND ITS DECISION VARIABLES
    # ==============================================================

    # This function does not solve the model.
    # solver.py will receive these objects and call CPLEX.

    return model, weights, selected, risk_aversion


# ==============================================================
# END OF FILE: model.py
# ==============================================================
