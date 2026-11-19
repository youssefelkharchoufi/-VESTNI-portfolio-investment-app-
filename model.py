# =============================================================================
# STEP 1 -- IMPORTS
# =============================================================================
import warnings
from typing import List, Optional, Sequence, Tuple

import numpy as np
from docplex.mp.model import Model


# =============================================================================
# STEP 2 -- MODEL PARAMETERS (single place to modify configuration)
# =============================================================================
# Investment universe size.
N_ASSETS: int = 112

# Cardinality limits: number of selected assets k must satisfy
# MIN_ASSETS <= k <= MAX_ASSETS.
MIN_ASSETS: int = 5
MAX_ASSETS: int = 10

# PROVISIONAL allocation bounds (experimental starting values, not
# scientifically calibrated and not universal financial standards).
#   LOWER_BOUND: every selected asset receives at least this fraction.
#   UPPER_BOUND: no asset receives more than this fraction.
LOWER_BOUND: float = 0.01
UPPER_BOUND: float = 0.30

# Numerical tolerances ---------------------------------------------------------
# Symmetry: max|Sigma - Sigma'| must not exceed SYMMETRY_TOLERANCE * max|Sigma|
# (relative to the matrix scale, since covariances can be very small numbers).
SYMMETRY_TOLERANCE: float = 1e-8

# Positive semidefiniteness: the smallest eigenvalue of Sigma must be at least
# -PSD_TOLERANCE * (largest absolute eigenvalue). This accepts the tiny negative
# eigenvalues (~1e-16 relative) produced by floating-point arithmetic while still
# rejecting genuinely indefinite matrices. A matrix that passes this test is
# NOT modified (no eigenvalue clipping).
PSD_TOLERANCE: float = 1e-8

# Tolerance for the bound/cardinality compatibility inequalities k*l <= 1 <= k*u.
BOUND_FEASIBILITY_TOLERANCE: float = 1e-12


# =============================================================================
# STEP 3 -- INPUT INTERFACE (see build_portfolio_model, STEP 5)
# =============================================================================
# Inputs (all passed as function arguments; nothing is loaded from files):
#   expected_returns      : array-like, shape (N_ASSETS,)  -- mu_stat OR mu_ml
#   covariance_matrix     : array-like, shape (N_ASSETS, N_ASSETS) -- Sigma
#   risk_aversion         : float >= 0 (lambda, from the frontend)
#   asset_ids             : optional identifiers matching expected_returns
#   covariance_asset_ids  : optional identifiers matching Sigma rows/columns
# Units: mu and Sigma must refer to the same period (e.g. both annual).


# =============================================================================
# STEP 4 -- INPUT VALIDATION
# =============================================================================
def _to_float_array(values, name: str) -> np.ndarray:
    """Convert to a float64 array, rejecting non-numeric/complex data and NaN/inf."""
    try:
        array = np.asarray(values)
        if array.dtype == bool or not (
            np.issubdtype(array.dtype, np.integer)
            or np.issubdtype(array.dtype, np.floating)
        ):
            raise TypeError(f"unsupported dtype {array.dtype}")
        array = array.astype(float)
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{name} must contain only real numeric values: {exc}") from exc

    if not np.all(np.isfinite(array)):
        bad = np.argwhere(~np.isfinite(array))[0]
        raise ValueError(
            f"{name} contains NaN or infinite values (first at index {tuple(bad)})."
        )
    return array


def validate_expected_returns(expected_returns, n_assets: int = N_ASSETS) -> np.ndarray:
    """Return expected returns as a 1-D float array of length n_assets, or raise."""
    mu = _to_float_array(expected_returns, "expected_returns")
    if mu.shape != (n_assets,):
        raise ValueError(
            f"expected_returns must be a 1-D vector of length {n_assets}; "
            f"got shape {mu.shape}."
        )
    return mu


def validate_covariance_matrix(
    covariance_matrix,
    n_assets: int = N_ASSETS,
    symmetry_tolerance: float = SYMMETRY_TOLERANCE,
    psd_tolerance: float = PSD_TOLERANCE,
) -> np.ndarray:
    """
    Validate Sigma (shape, finiteness, symmetry, positive semidefiniteness).

    Returns Sigma as float array, exactly symmetrized as (S + S')/2. This only
    removes floating-point asymmetry already accepted by the tolerance check; it
    does not change any financial information.
    """
    sigma = _to_float_array(covariance_matrix, "covariance_matrix")
    if sigma.shape != (n_assets, n_assets):
        raise ValueError(
            f"covariance_matrix must have shape ({n_assets}, {n_assets}); "
            f"got {sigma.shape}."
        )

    scale = float(np.max(np.abs(sigma)))
    asymmetry = float(np.max(np.abs(sigma - sigma.T)))
    if asymmetry > symmetry_tolerance * scale:
        raise ValueError(
            "covariance_matrix is not symmetric within tolerance: "
            f"max|Sigma - Sigma^T| = {asymmetry:.3e} > "
            f"{symmetry_tolerance:g} * max|Sigma| = {symmetry_tolerance * scale:.3e}."
        )
    sigma = 0.5 * (sigma + sigma.T)

    # Sigma must be PSD for the maximization objective to be concave (i.e. a
    # convex MIQP for CPLEX). Eigenvalues of a symmetric matrix are real.
    eigenvalues = np.linalg.eigvalsh(sigma)
    min_eig = float(eigenvalues[0])
    eig_scale = float(np.max(np.abs(eigenvalues)))
    if min_eig < -psd_tolerance * eig_scale:
        raise ValueError(
            "covariance_matrix is not positive semidefinite: smallest eigenvalue "
            f"{min_eig:.3e} < -{psd_tolerance:g} * max|eigenvalue| "
            f"= {-psd_tolerance * eig_scale:.3e}. The model would be non-convex."
        )
    return sigma


def validate_risk_aversion(risk_aversion) -> float:
    """Return lambda as a float; it must be a real, finite, nonnegative number."""
    if isinstance(risk_aversion, (bool, np.bool_)) or not isinstance(
        risk_aversion, (int, float, np.integer, np.floating)
    ):
        raise TypeError(
            f"risk_aversion must be a real number; got {type(risk_aversion).__name__}."
        )
    value = float(risk_aversion)
    if not np.isfinite(value):
        raise ValueError(f"risk_aversion must be finite; got {value}.")
    if value < 0:
        raise ValueError(f"risk_aversion must be nonnegative; got {value}.")
    return value


def validate_bounds(
    lower_bound: float = LOWER_BOUND,
    upper_bound: float = UPPER_BOUND,
    min_assets: int = MIN_ASSETS,
    max_assets: int = MAX_ASSETS,
    n_assets: int = N_ASSETS,
) -> None:
    """
    Validate allocation bounds and their compatibility with the cardinality
    limits and the full-investment constraint.

    With uniform bounds, selecting k assets is feasible iff k*l <= 1 <= k*u.
    At least one integer k in [min_assets, max_assets] must satisfy this.
    """
    for name, value in (("min_assets", min_assets), ("max_assets", max_assets),
                        ("n_assets", n_assets)):
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
            raise TypeError(f"{name} must be an integer; got {value!r}.")
    if not 1 <= min_assets <= max_assets <= n_assets:
        raise ValueError(
            "Cardinality limits must satisfy 1 <= MIN_ASSETS <= MAX_ASSETS <= "
            f"N_ASSETS; got {min_assets}, {max_assets}, {n_assets}."
        )

    for name, value in (("lower_bound", lower_bound), ("upper_bound", upper_bound)):
        if isinstance(value, (bool, np.bool_)) or not isinstance(
            value, (int, float, np.integer, np.floating)
        ):
            raise TypeError(f"{name} must be a real number; got {value!r}.")
        if not np.isfinite(value):
            raise ValueError(f"{name} must be finite; got {value}.")
    if lower_bound <= 0:
        raise ValueError(f"lower_bound must be positive; got {lower_bound}.")
    if upper_bound <= 0:
        raise ValueError(f"upper_bound must be positive; got {upper_bound}.")
    if lower_bound > upper_bound:
        raise ValueError(
            f"lower_bound ({lower_bound}) must not exceed upper_bound ({upper_bound})."
        )
    if upper_bound > 1:
        raise ValueError(f"upper_bound must be at most 1; got {upper_bound}.")

    tol = BOUND_FEASIBILITY_TOLERANCE
    feasible_k = [
        k for k in range(min_assets, max_assets + 1)
        if k * lower_bound <= 1 + tol and 1 <= k * upper_bound + tol
    ]
    if not feasible_k:
        raise ValueError(
            f"Bounds [{lower_bound}, {upper_bound}] are incompatible with "
            f"cardinality {min_assets}..{max_assets}: no k in that range satisfies "
            "k*l <= 1 <= k*u."
        )


def validate_asset_ids(asset_ids, n_assets: int, name: str) -> List:
    """Validate an identifier sequence (length, uniqueness); returns it as a list."""
    if isinstance(asset_ids, (str, bytes)):
        raise TypeError(f"{name} must be a sequence of identifiers, not a single string.")
    try:
        ids = list(asset_ids)
    except TypeError as exc:
        raise TypeError(f"{name} must be an iterable of asset identifiers.") from exc
    if len(ids) != n_assets:
        raise ValueError(f"{name} must contain {n_assets} identifiers; got {len(ids)}.")
    try:
        unique_count = len(set(ids))
    except TypeError as exc:
        raise TypeError(f"{name} must contain hashable identifiers.") from exc
    if unique_count != n_assets:
        raise ValueError(f"{name} contains duplicate identifiers.")
    return ids


def validate_asset_order(
    asset_ids: Optional[Sequence],
    covariance_asset_ids: Optional[Sequence],
    n_assets: int = N_ASSETS,
) -> None:
    """
    Check that expected returns and Sigma refer to the same assets in the same
    order. Data are never reordered; any mismatch raises an error.

    If only one identifier list is given, ordering cannot be verified and a
    warning is issued.
    """
    ids = None if asset_ids is None else validate_asset_ids(
        asset_ids, n_assets, "asset_ids")
    cov_ids = None if covariance_asset_ids is None else validate_asset_ids(
        covariance_asset_ids, n_assets, "covariance_asset_ids")

    if ids is None and cov_ids is None:
        return
    if ids is None or cov_ids is None:
        warnings.warn(
            "Only one of asset_ids / covariance_asset_ids was provided: the asset "
            "order of expected_returns and covariance_matrix cannot be verified.",
            stacklevel=3,
        )
        return
    for position, (a, b) in enumerate(zip(ids, cov_ids)):
        if a != b:
            raise ValueError(
                "Asset order mismatch between expected returns and covariance "
                f"matrix at position {position}: {a!r} != {b!r}. Data were NOT "
                "reordered; align them before calling the model."
            )


# =============================================================================
# STEP 5 -- FUNCTION DEFINITION
# =============================================================================
def build_portfolio_model(
    expected_returns,
    covariance_matrix,
    risk_aversion,
    asset_ids: Optional[Sequence] = None,
    covariance_asset_ids: Optional[Sequence] = None,
) -> Tuple[Model, list, list, float]:
    """
    Build the cardinality-constrained Markowitz MIQP (without solving it).

    Parameters
    ----------
    expected_returns : array-like, shape (N_ASSETS,)
        Expected-return vector mu (pass mu_stat for Portfolio A, mu_ml for B).
    covariance_matrix : array-like, shape (N_ASSETS, N_ASSETS)
        Covariance matrix Sigma (same for both portfolios), same period as mu.
    risk_aversion : float
        Risk-aversion coefficient lambda >= 0, passed directly (no conversion).
    asset_ids, covariance_asset_ids : optional sequences
        Identifiers for the entries of expected_returns / rows of Sigma. If both
        are given, their exact order equality is verified.

    Returns
    -------
    (model, weights, selected, risk_aversion)
        model        : docplex Model, ready to be solved by a separate module.
        weights      : list of 112 continuous variables w_0..w_111 (input order).
        selected     : list of 112 binary variables z_0..z_111 (input order).
        risk_aversion: validated lambda (float).
    """
    # ---- Validation (STEP 4 helpers) ----
    mu = validate_expected_returns(expected_returns)
    sigma = validate_covariance_matrix(covariance_matrix)
    lam = validate_risk_aversion(risk_aversion)
    validate_bounds()
    validate_asset_order(asset_ids, covariance_asset_ids)

    model = Model(name="cardinality_constrained_markowitz_miqp")

    # =========================================================================
    # STEP 6 -- DECISION VARIABLES
    # =========================================================================
    # w_i >= 0 (long-only). The upper limit is enforced only through the
    # linking constraints below, to avoid duplicated bounds.
    weights = [model.continuous_var(lb=0.0, name=f"w_{i}") for i in range(N_ASSETS)]
    # z_i in {0, 1}: asset i selected or not.
    selected = [model.binary_var(name=f"z_{i}") for i in range(N_ASSETS)]

    # =========================================================================
    # STEP 7 -- OBJECTIVE FUNCTION:  max  w'mu - lambda * w'Sigma w
    # =========================================================================
    expected_portfolio_return = model.sum(
        float(mu[i]) * weights[i] for i in range(N_ASSETS)
    )
    # w'Sigma w = sum_i w_i * (sum_j Sigma_ij w_j): every entry of Sigma is used
    # exactly once (diagonal variances and all off-diagonal covariances).
    portfolio_variance = model.sum(
        weights[i] * model.scal_prod(weights, sigma[i].tolist())
        for i in range(N_ASSETS)
    )
    model.maximize(expected_portfolio_return - lam * portfolio_variance)

    # =========================================================================
    # STEP 8 -- CONSTRAINTS
    # =========================================================================
    # 1. Fully invested: sum_i w_i = 1
    model.add_constraint(model.sum(weights) == 1, ctname="fully_invested")

    # 2-3. Linking: l*z_i <= w_i <= u*z_i  (z_i = 0 forces w_i = 0)
    for i in range(N_ASSETS):
        model.add_constraint(weights[i] >= LOWER_BOUND * selected[i],
                             ctname=f"link_lower_{i}")
        model.add_constraint(weights[i] <= UPPER_BOUND * selected[i],
                             ctname=f"link_upper_{i}")

    # 4-5. Cardinality: MIN_ASSETS <= sum_i z_i <= MAX_ASSETS
    number_selected = model.sum(selected)
    model.add_constraint(number_selected >= MIN_ASSETS, ctname="min_cardinality")
    model.add_constraint(number_selected <= MAX_ASSETS, ctname="max_cardinality")

    # 6-7. Domains (w_i >= 0, z_i binary) are declared on the variables above.

    # =========================================================================
    # STEP 9 -- RETURN THE MODEL (not solved here)
    # =========================================================================
    return model, weights, selected, lam