# =============================================================================
# BLOCK 1 -- IMPORTS AND DEPENDENCIES
# =============================================================================
from __future__ import annotations

import hashlib
import math
import time
import warnings
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

try: 
    from . import model as model_def
except ImportError:  # flat layout: solver.py next to model.py
    import model as model_def

__all__ = [
    "SolverConfig",
    "ValidationTolerances",
    "SolveStatus",
    "ComparisonStatus",
    "PortfolioResult",
    "ComparisonResult",
    "PortfolioOptimizationError",
    "solve_portfolio_model",
    "solve_both_portfolios",
]

PORTFOLIO_A_NAME = "A_STATISTICAL"
PORTFOLIO_B_NAME = "B_MACHINE_LEARNING"
PORTFOLIO_A_METHOD = "statistical expected returns (mu_stat, Team 3)"
PORTFOLIO_B_METHOD = "machine-learning expected returns (mu_ml, Team 4)"


# =============================================================================
# BLOCK 2 -- SOLVER CONFIGURATION AND TOLERANCES
# =============================================================================
@dataclass(frozen=True)
class SolverConfig:
    """
    Centralized CPLEX settings. ONE instance is shared by both portfolios, so
    the two optimizations are run under identical solver conditions.

    time_limit_seconds : wall-clock limit per portfolio. 300 s is a conservative
        cap for a 224-variable convex MIQP; it protects the application from
        hanging. If it is hit, an incumbent (if any) is reported as NOT proven
        optimal.
    mip_gap : relative MIP gap at which CPLEX may stop and declare optimality.
        1e-4 is CPLEX's own default (0.01 %). "Optimal" therefore means optimal
        within this gap; the achieved gap is always reported.
    threads : 1 by default for reproducibility. Both runs behave the same way
        regardless of the machine's core count. Raise it only if speed matters
        more than strict run-to-run comparability; None leaves CPLEX's default.
    log_output : print the CPLEX log to stdout (useful when debugging).
    """

    time_limit_seconds: float = 300.0
    mip_gap: float = 1e-4
    threads: Optional[int] = 1
    log_output: bool = False

    def __post_init__(self) -> None:
        t = self.time_limit_seconds
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) or t <= 0:
            raise ValueError(f"time_limit_seconds must be a positive finite number; got {t!r}.")
        g = self.mip_gap
        if isinstance(g, bool) or not isinstance(g, (int, float)) or not math.isfinite(g) or not 0 <= g < 1:
            raise ValueError(f"mip_gap must be in [0, 1); got {g!r}.")
        th = self.threads
        if th is not None and (isinstance(th, bool) or not isinstance(th, int) or th < 1):
            raise ValueError(f"threads must be None or an integer >= 1; got {th!r}.")
        if not isinstance(self.log_output, bool):
            raise TypeError("log_output must be a bool.")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationTolerances:
    """
    Tolerances of the independent post-solve checks. Defaults mirror CPLEX's own
    defaults, because CPLEX itself only guarantees feasibility up to them:

    binary        : 1e-5, CPLEX default integrality tolerance. A binary value
                    within this distance of 0/1 is accepted as that integer.
                    Anything farther is rejected, never silently rounded.
    feasibility   : 1e-6, CPLEX default primal feasibility tolerance (budget
                    constraint, non-negativity, bounds).
    objective     : 1e-6, relative to max(1, |objective|), for the comparison of
                    CPLEX's objective with the recomputed w'mu - lambda w'Sigma w.
    variance      : 1e-12, allowed negative round-off of w'Sigma w (Sigma is PSD).
    """

    binary: float = 1e-5
    feasibility: float = 1e-6
    objective: float = 1e-6
    variance: float = 1e-12

    def __post_init__(self) -> None:
        for name in ("binary", "feasibility", "objective", "variance"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"tolerance '{name}' must be a positive finite number; got {value!r}.")


# =============================================================================
# BLOCK 3a -- RESULT STRUCTURES AND STATUS VOCABULARY
# =============================================================================
class SolveStatus(str, Enum):
    """Outcome of ONE portfolio run (what CPLEX actually reported)."""

    OPTIMAL = "OPTIMAL"                                  # CPLEX confirmed optimality (within mip_gap)
    FEASIBLE_NOT_PROVEN = "FEASIBLE_NOT_PROVEN"          # incumbent exists, optimality NOT proven
    TIME_LIMIT_WITH_INCUMBENT = "TIME_LIMIT_WITH_INCUMBENT"
    TIME_LIMIT_NO_INCUMBENT = "TIME_LIMIT_NO_INCUMBENT"
    INFEASIBLE = "INFEASIBLE"
    SOLVER_FAILURE = "SOLVER_FAILURE"                    # exception, license limit, unknown status...
    MODEL_BUILD_FAILED = "MODEL_BUILD_FAILED"            # build_portfolio_model / input rejected


class ComparisonStatus(str, Enum):
    COMPLETE = "COMPLETE"   # both portfolios usable
    PARTIAL = "PARTIAL"     # exactly one usable: the comparison is NOT complete
    FAILED = "FAILED"       # none usable


@dataclass
class PortfolioResult:
    """
    Result of one portfolio. ``feasible_solution_exists`` and ``optimality_proven``
    describe the SOLVER; ``validation`` describes the independent post-solve
    checks; ``usable`` is True only if a solution exists AND passed validation.
    Vectors are in the input asset order (never reordered).
    """

    portfolio_name: str
    methodology: str
    status: SolveStatus
    risk_aversion: Optional[float] = None
    asset_ids: Optional[List[Any]] = None
    # --- optimization results ---
    weights: Optional[List[float]] = None
    selected: Optional[List[int]] = None            # binary decisions (0/1), validated
    selected_indices: Optional[List[int]] = None
    selected_asset_ids: Optional[List[Any]] = None
    selected_weights: Optional[List[float]] = None
    n_selected: Optional[int] = None
    expected_return: Optional[float] = None         # recomputed: w'mu
    variance: Optional[float] = None                # recomputed: w'Sigma w
    volatility: Optional[float] = None
    objective_value: Optional[float] = None         # as reported by CPLEX
    objective_recomputed: Optional[float] = None    # w'mu - lambda * w'Sigma w
    # --- solver diagnostics ---
    feasible_solution_exists: bool = False
    optimality_proven: bool = False
    solve_time_seconds: Optional[float] = None
    best_bound: Optional[float] = None
    mip_gap: Optional[float] = None                 # CPLEX relative MIP gap
    nodes_processed: Optional[int] = None
    solver_status_code: Optional[int] = None
    solver_status_text: Optional[str] = None
    # --- post-solve validation and provenance ---
    validation: Optional[Dict[str, Any]] = None
    usable: bool = False
    covariance_sha256: Optional[str] = None
    error: Optional[str] = None
    warning_messages: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return _to_plain(asdict(self))


@dataclass
class ComparisonResult:
    """Comparison-ready output of ``solve_both_portfolios``."""

    status: ComparisonStatus
    comparison_complete: bool
    portfolio_a: PortfolioResult
    portfolio_b: PortfolioResult
    risk_aversion: float
    solver_config: Dict[str, Any]
    validation_tolerances: Dict[str, Any]
    model_settings: Dict[str, Any]          # bounds/cardinality, read from model.py
    covariance_metadata: Dict[str, Any]     # shape + hash, NOT the matrix itself
    asset_ids: Optional[List[Any]] = None
    warning_messages: List[str] = field(default_factory=list)
    error_messages: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return _to_plain(asdict(self))


class PortfolioOptimizationError(RuntimeError):
    """Raised by ``solve_both_portfolios(raise_on_failure=True)``; carries the result."""

    def __init__(self, message: str, result: ComparisonResult) -> None:
        super().__init__(message)
        self.result = result


def _to_plain(obj: Any) -> Any:
    """Recursively turn Enums/NumPy scalars into plain JSON-friendly Python values."""
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_plain(v) for v in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    return obj


# =============================================================================
# BLOCK 3b -- SMALL HELPERS
# =============================================================================
def _finite_or_none(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _int_or_none(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _covariance_hash(sigma: np.ndarray) -> str:
    """Fingerprint proving that both portfolios received the same Sigma."""
    return hashlib.sha256(np.ascontiguousarray(sigma, dtype=float).tobytes()).hexdigest()


def _apply_solver_config(model: Any, config: SolverConfig) -> None:
    """Translate SolverConfig into CPLEX parameters (identical for A and B)."""
    model.parameters.timelimit = config.time_limit_seconds
    model.parameters.mip.tolerances.mipgap = config.mip_gap
    if config.threads is not None:
        model.parameters.threads = config.threads


# CPLEX MIP status codes (CPXMIP_*) used to classify the outcome.
_CPLEX_OPTIMAL_CODES = {101, 102}   # optimal / optimal within gap tolerance
_CPLEX_INFEASIBLE_CODES = {103}
_CPLEX_TIME_LIMIT_FEASIBLE = 107
_CPLEX_TIME_LIMIT_INFEASIBLE = 108  # time limit, no incumbent


def _classify_status(has_solution: bool, code: Optional[int], solve_status_name: Optional[str]) -> SolveStatus:
    """
    Map CPLEX's report to SolveStatus. A solution is called OPTIMAL only if
    CPLEX itself says so; every other incumbent is FEASIBLE_NOT_PROVEN (or the
    more specific TIME_LIMIT_WITH_INCUMBENT).
    """
    if has_solution:
        if code in _CPLEX_OPTIMAL_CODES or (code is None and solve_status_name == "OPTIMAL_SOLUTION"):
            return SolveStatus.OPTIMAL
        if code == _CPLEX_TIME_LIMIT_FEASIBLE:
            return SolveStatus.TIME_LIMIT_WITH_INCUMBENT
        return SolveStatus.FEASIBLE_NOT_PROVEN
    if code in _CPLEX_INFEASIBLE_CODES or solve_status_name == "INFEASIBLE_SOLUTION":
        return SolveStatus.INFEASIBLE
    if code == _CPLEX_TIME_LIMIT_INFEASIBLE:
        return SolveStatus.TIME_LIMIT_NO_INCUMBENT
    return SolveStatus.SOLVER_FAILURE


def _describe_solver_exception(exc: Exception) -> str:
    text = f"{type(exc).__name__}: {exc}"
    lowered = text.lower()
    if "1016" in lowered or "promotional" in lowered or "size limit" in lowered:
        text += (" -- this looks like the CPLEX Community Edition model-size limit "
                 "(1000 variables / 1000 constraints).")
    elif "no cplex runtime" in lowered or ("runtime" in lowered and "cplex" in lowered):
        text += " -- CPLEX does not seem to be installed or discoverable by DOcplex."
    return text


# =============================================================================
# BLOCK 3c -- INDEPENDENT POST-SOLVE VALIDATION
# =============================================================================
def _validate_solution(
    w: np.ndarray,
    z_raw: np.ndarray,
    mu: np.ndarray,
    sigma: np.ndarray,
    lam: float,
    objective_solver: Optional[float],
    tol: ValidationTolerances,
) -> Tuple[Dict[str, Any], Optional[np.ndarray], Dict[str, Optional[float]]]:
    """
    Check the extracted solution with NumPy only (no CPLEX). Bounds and
    cardinality limits are read from model.py, never redefined here.

    Returns (report, z_int, metrics). ``z_int`` is None when the binaries are not
    sufficiently close to 0/1 (they are NOT rounded in that case).
    """
    lower, upper = model_def.LOWER_BOUND, model_def.UPPER_BOUND
    k_min, k_max = model_def.MIN_ASSETS, model_def.MAX_ASSETS

    checks: Dict[str, bool] = {}
    failures: List[str] = []
    skipped: List[str] = []
    metrics: Dict[str, Optional[float]] = {
        "expected_return": None, "variance": None, "volatility": None, "objective": None}

    def record(name: str, ok: bool, message: str) -> None:
        checks[name] = bool(ok)
        if not ok:
            failures.append(f"{name}: {message}")

    finite = bool(np.all(np.isfinite(w)) and np.all(np.isfinite(z_raw)))
    record("finite_values", finite, "NaN or infinite value in the extracted solution")
    if not finite:
        skipped = ["all other checks"]
        return _report(checks, failures, skipped), None, metrics

    # --- financial metrics ---
    expected_return = float(w @ mu)
    variance = float(w @ sigma @ w)
    objective = expected_return - lam * variance
    metrics.update(expected_return=expected_return, variance=variance,
                   volatility=math.sqrt(max(variance, 0.0)), objective=objective)

    # --- binary integrity ---
    distance = np.minimum(np.abs(z_raw), np.abs(1.0 - z_raw))
    binary_ok = bool(np.all(distance <= tol.binary))
    record("binary_values", binary_ok,
           f"max distance to {{0,1}} is {distance.max():.3e} > {tol.binary:g}")

    # --- weight-level checks ---
    record("weights_sum_to_one", abs(float(w.sum()) - 1.0) <= tol.feasibility,
           f"sum(w) = {w.sum():.10f}")
    record("weights_non_negative", float(w.min()) >= -tol.feasibility,
           f"min(w) = {w.min():.3e}")
    record("variance_non_negative", variance >= -tol.variance, f"variance = {variance:.3e}")
    if objective_solver is None:
        skipped.append("objective_consistent (no objective value from solver)")
    else:
        scale = max(1.0, abs(objective))
        record("objective_consistent", abs(objective_solver - objective) <= tol.objective * scale,
               f"CPLEX {objective_solver:.10g} vs recomputed {objective:.10g}")

    # --- checks that need integer decisions ---
    z_int: Optional[np.ndarray] = None
    if binary_ok:
        z_int = np.rint(z_raw).astype(int)
        mask = z_int == 1
        k = int(mask.sum())
        selected_w, unselected_w = w[mask], w[~mask]
        record("cardinality", k_min <= k <= k_max, f"{k} assets selected, allowed {k_min}..{k_max}")
        record("selected_weights_within_bounds",
               selected_w.size > 0 and float(selected_w.min()) >= lower - tol.feasibility
               and float(selected_w.max()) <= upper + tol.feasibility,
               f"selected weights must lie in [{lower}, {upper}]")
        record("selected_assets_nonzero",
               selected_w.size > 0 and bool(np.all(selected_w > tol.feasibility)),
               "a selected asset has (numerically) zero weight")
        # z may be off by `binary`, so w <= upper*z allows a weight of upper*binary.
        zero_tol = upper * tol.binary + tol.feasibility
        record("unselected_assets_zero",
               unselected_w.size == 0 or float(np.max(np.abs(unselected_w))) <= zero_tol,
               f"an unselected asset has weight > {zero_tol:.1e}")
    else:
        skipped += ["cardinality", "selected_weights_within_bounds",
                    "selected_assets_nonzero", "unselected_assets_zero"]

    return _report(checks, failures, skipped), z_int, metrics


def _report(checks: Dict[str, bool], failures: List[str], skipped: List[str]) -> Dict[str, Any]:
    # A check skipped because the binaries/values were invalid means NOT passed.
    # Only a missing solver objective value (nothing to compare) is tolerated.
    blocking_skips = [s for s in skipped if not s.startswith("objective_consistent")]
    return {"passed": not failures and not blocking_skips,
            "checks": checks, "failures": failures, "skipped": skipped}


# =============================================================================
# BLOCK 3 -- SOLVE ONE ALREADY-BUILT PORTFOLIO MODEL
# =============================================================================
def solve_portfolio_model(
    model: Any,
    weights: Sequence[Any],
    selected: Sequence[Any],
    *,
    expected_returns: Sequence[float],
    covariance_matrix: np.ndarray,
    risk_aversion: float,
    portfolio_name: str,
    methodology: str,
    asset_ids: Optional[Sequence[Any]] = None,
    config: Optional[SolverConfig] = None,
    tolerances: Optional[ValidationTolerances] = None,
) -> PortfolioResult:
    """
    Solve ONE DOcplex model returned by ``model.build_portfolio_model`` and
    return a PortfolioResult. Solver-level problems (infeasible, time limit,
    exceptions, license limits) are reported in the result, not raised; only
    programming errors (inconsistent argument shapes) raise.

    ``expected_returns`` / ``covariance_matrix`` / ``risk_aversion`` must be the
    SAME validated values the model was built with; they are used only for the
    independent post-solve checks.
    """
    config = config or SolverConfig()
    tolerances = tolerances or ValidationTolerances()

    n = len(weights)
    mu = np.asarray(expected_returns, dtype=float)
    sigma = np.asarray(covariance_matrix, dtype=float)
    if len(selected) != n or mu.shape != (n,) or sigma.shape != (n, n):
        raise ValueError(
            f"Inconsistent dimensions: {n} weight variables, {len(selected)} selection "
            f"variables, mu {mu.shape}, Sigma {sigma.shape}.")
    ids = None if asset_ids is None else list(asset_ids)
    if ids is not None and len(ids) != n:
        raise ValueError(f"asset_ids has {len(ids)} entries, expected {n}.")

    result = PortfolioResult(
        portfolio_name=portfolio_name, methodology=methodology,
        status=SolveStatus.SOLVER_FAILURE, risk_aversion=float(risk_aversion),
        asset_ids=ids, covariance_sha256=_covariance_hash(sigma))

    # --- configure and solve ---
    started = time.perf_counter()
    try:
        _apply_solver_config(model, config)
        solution = model.solve(log_output=config.log_output)
    except Exception as exc:  # DOcplex/CPLEX raise several unrelated exception types
        result.solve_time_seconds = time.perf_counter() - started
        result.error = _describe_solver_exception(exc)
        return result
    wall_time = time.perf_counter() - started

    # --- diagnostics (each one is optional in the installed API) ---
    details = getattr(model, "solve_details", None)
    code = _int_or_none(getattr(details, "status_code", None))
    result.solver_status_code = code
    result.solver_status_text = getattr(details, "status", None)
    result.solve_time_seconds = _finite_or_none(getattr(details, "time", None))
    if result.solve_time_seconds is None:
        result.solve_time_seconds = wall_time
    result.best_bound = _finite_or_none(getattr(details, "best_bound", None))
    result.mip_gap = _finite_or_none(getattr(details, "mip_relative_gap", None))
    result.nodes_processed = _int_or_none(getattr(details, "nb_nodes_processed", None))

    solve_status_name = getattr(getattr(model, "solve_status", None), "name", None)
    has_solution = solution is not None
    result.feasible_solution_exists = has_solution
    result.status = _classify_status(has_solution, code, solve_status_name)
    result.optimality_proven = result.status is SolveStatus.OPTIMAL

    if not has_solution:
        result.error = (f"No feasible solution: {result.status.value} "
                        f"(CPLEX status {code}: {result.solver_status_text}).")
        return result

    # --- extraction ---
    try:
        w_raw = np.array([solution.get_value(v) for v in weights], dtype=float)
        z_raw = np.array([solution.get_value(v) for v in selected], dtype=float)
        result.objective_value = _finite_or_none(solution.get_objective_value())
    except Exception as exc:
        result.status = SolveStatus.SOLVER_FAILURE
        result.error = f"Could not extract the solution: {type(exc).__name__}: {exc}"
        return result

    # --- independent validation ---
    report, z_int, metrics = _validate_solution(
        w_raw, z_raw, mu, sigma, float(risk_aversion), result.objective_value, tolerances)
    result.validation = report
    result.usable = bool(report["passed"])

    if np.all(np.isfinite(w_raw)):
        result.weights = w_raw.tolist()   # kept even if validation fails, for diagnosis
    result.expected_return = metrics["expected_return"]
    result.variance = metrics["variance"]
    result.volatility = metrics["volatility"]
    result.objective_recomputed = metrics["objective"]

    if z_int is not None:
        idx = [int(i) for i in np.flatnonzero(z_int == 1)]
        result.selected = z_int.tolist()
        result.selected_indices = idx
        result.selected_asset_ids = None if ids is None else [ids[i] for i in idx]
        result.selected_weights = [float(w_raw[i]) for i in idx]
        result.n_selected = len(idx)

    if not result.usable:
        result.error = "Post-solve validation failed: " + "; ".join(
            report["failures"] + report["skipped"])
    if result.status in (SolveStatus.TIME_LIMIT_WITH_INCUMBENT, SolveStatus.FEASIBLE_NOT_PROVEN):
        result.warning_messages.append(
            "Feasible solution returned, but CPLEX did NOT prove optimality "
            f"(status {code}: {result.solver_status_text}; gap {result.mip_gap}).")
    return result


# =============================================================================
# BLOCKS 4 & 5 -- BUILD AND SOLVE PORTFOLIO A / PORTFOLIO B
# =============================================================================
def _run_portfolio(
    portfolio_name: str,
    methodology: str,
    expected_returns: Any,
    sigma: np.ndarray,
    risk_aversion: float,
    return_asset_ids: Optional[Sequence[Any]],
    covariance_asset_ids: Optional[Sequence[Any]],
    result_asset_ids: Optional[Sequence[Any]],
    config: SolverConfig,
    tolerances: ValidationTolerances,
) -> PortfolioResult:
    """
    Shared code path of Portfolio A and B (so they cannot diverge): build a NEW
    model with ``model.build_portfolio_model`` and solve it. Only
    ``expected_returns`` differs between the two calls.
    """
    def failed(message: str) -> PortfolioResult:
        return PortfolioResult(
            portfolio_name=portfolio_name, methodology=methodology,
            status=SolveStatus.MODEL_BUILD_FAILED, risk_aversion=risk_aversion,
            asset_ids=None if result_asset_ids is None else list(result_asset_ids),
            covariance_sha256=_covariance_hash(sigma), error=message)

    mdl = None
    try:
        mu = model_def.validate_expected_returns(expected_returns)
        mdl, weights, selected, lam_used = model_def.build_portfolio_model(
            mu, sigma, risk_aversion,
            asset_ids=return_asset_ids, covariance_asset_ids=covariance_asset_ids)
        if lam_used != risk_aversion:
            return failed(f"model.py returned risk_aversion={lam_used!r}, expected {risk_aversion!r}.")
    except Exception as exc:  # a bad mu must only fail THIS portfolio
        return failed(f"{type(exc).__name__}: {exc}")

    try:
        return solve_portfolio_model(
            mdl, weights, selected,
            expected_returns=mu, covariance_matrix=sigma, risk_aversion=risk_aversion,
            portfolio_name=portfolio_name, methodology=methodology,
            asset_ids=result_asset_ids, config=config, tolerances=tolerances)
    finally:
        try:
            mdl.end()  # release CPLEX resources; the model is never reused
        except Exception:
            pass


def _resolve_asset_ids(
    asset_ids: Optional[Sequence[Any]],
    ml_asset_ids: Optional[Sequence[Any]],
    covariance_asset_ids: Optional[Sequence[Any]],
    n_assets: int,
) -> Tuple[Optional[List[Any]], List[str]]:
    """
    Check that every identifier list supplied (mu_stat, mu_ml, Sigma) is exactly
    identical, element by element. Nothing is ever reordered.
    """
    supplied = {name: ids for name, ids in (
        ("asset_ids", asset_ids), ("ml_asset_ids", ml_asset_ids),
        ("covariance_asset_ids", covariance_asset_ids)) if ids is not None}
    if not supplied:
        return None, ["No asset identifiers supplied: asset alignment between mu_stat, "
                      "mu_ml and Sigma is assumed positional and could NOT be verified."]
    checked = {name: model_def.validate_asset_ids(ids, n_assets, name)
               for name, ids in supplied.items()}
    (ref_name, reference), *others = checked.items()
    for name, ids in others:
        for position, (a, b) in enumerate(zip(reference, ids)):
            if a != b:
                raise ValueError(
                    f"Asset order mismatch between {ref_name} and {name} at position "
                    f"{position}: {a!r} != {b!r}. Data were NOT reordered; align them first.")
    notes: List[str] = []
    if len(checked) == 1:
        notes.append(f"Only {ref_name} was supplied: alignment of the other inputs "
                     "could not be verified.")
    elif ml_asset_ids is None:
        notes.append("ml_asset_ids not supplied: mu_ml is ASSUMED to follow the same asset "
                     "order as mu_stat.")
    return reference, notes


# =============================================================================
# BLOCK 6 -- MAIN COMPARISON ORCHESTRATION
# =============================================================================
def solve_both_portfolios(
    mu_stat: Any,
    mu_ml: Any,
    Sigma: Any,
    risk_aversion: float,
    asset_ids: Optional[Sequence[Any]] = None,
    covariance_asset_ids: Optional[Sequence[Any]] = None,
    *,
    ml_asset_ids: Optional[Sequence[Any]] = None,
    config: Optional[SolverConfig] = None,
    tolerances: Optional[ValidationTolerances] = None,
    raise_on_failure: bool = False,
) -> ComparisonResult:
    """
    Build and solve Portfolio A (mu_stat) and Portfolio B (mu_ml) with the SAME
    Sigma, risk aversion, bounds/cardinality (from model.py) and solver config.
    The only varying input is the expected-return vector.

    Shared inputs (Sigma, risk_aversion, asset identifiers) are validated first;
    an error there raises (ValueError/TypeError), because no comparison is
    possible. A failure of ONE portfolio (bad mu, infeasible, time limit without
    incumbent...) is reported in its PortfolioResult and the other portfolio is
    preserved; ``status`` is then PARTIAL.

    Parameters
    ----------
    asset_ids : identifiers of mu_stat's entries.
    ml_asset_ids : identifiers of mu_ml's entries (optional extra check; if
        omitted, mu_ml is assumed to follow ``asset_ids``, with a warning).
    covariance_asset_ids : identifiers of Sigma's rows/columns.
    raise_on_failure : if True, raise PortfolioOptimizationError unless the
        comparison is COMPLETE (the partial result stays on the exception).
    """
    config = config or SolverConfig()
    tolerances = tolerances or ValidationTolerances()
    n_assets = model_def.N_ASSETS

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")

        # ---- shared-input validation (re-uses model.py's validators) ----
        sigma = model_def.validate_covariance_matrix(Sigma)   # float, symmetrized, PSD-checked
        lam = model_def.validate_risk_aversion(risk_aversion)
        model_def.validate_bounds()
        shared_ids, id_notes = _resolve_asset_ids(
            asset_ids, ml_asset_ids, covariance_asset_ids, n_assets)

        # ---- Portfolio A: mu_stat + Sigma ----
        result_a = _run_portfolio(
            PORTFOLIO_A_NAME, PORTFOLIO_A_METHOD, mu_stat, sigma, lam,
            asset_ids, covariance_asset_ids, shared_ids, config, tolerances)
        # ---- Portfolio B: mu_ml + the SAME sigma object (new, independent model) ----
        result_b = _run_portfolio(
            PORTFOLIO_B_NAME, PORTFOLIO_B_METHOD, mu_ml, sigma, lam,
            asset_ids if ml_asset_ids is None else ml_asset_ids,
            covariance_asset_ids, shared_ids, config, tolerances)

    # ---- overall status, warnings and errors ----
    warning_messages = list(id_notes)
    for item in caught:  # e.g. model.py's "only one id list" warning, de-duplicated
        text = str(item.message)
        if text not in warning_messages:
            warning_messages.append(text)
    error_messages: List[str] = []
    for res in (result_a, result_b):
        warning_messages += [f"[{res.portfolio_name}] {m}" for m in res.warning_messages]
        if res.error:
            error_messages.append(f"[{res.portfolio_name}] {res.error}")

    n_usable = int(result_a.usable) + int(result_b.usable)
    status = (ComparisonStatus.COMPLETE if n_usable == 2
              else ComparisonStatus.PARTIAL if n_usable == 1 else ComparisonStatus.FAILED)
    if status is ComparisonStatus.PARTIAL:
        warning_messages.append("Only one portfolio was solved: the comparison is NOT complete.")
    if (status is ComparisonStatus.COMPLETE
            and result_a.optimality_proven != result_b.optimality_proven):
        warning_messages.append("Only one of the two solutions is proven optimal; "
                                "interpret the comparison with care.")

    comparison = ComparisonResult(
        status=status,
        comparison_complete=status is ComparisonStatus.COMPLETE,
        portfolio_a=result_a,
        portfolio_b=result_b,
        risk_aversion=lam,
        solver_config=config.to_dict(),
        validation_tolerances=asdict(tolerances),
        model_settings={
            "n_assets": model_def.N_ASSETS,
            "lower_bound": model_def.LOWER_BOUND,
            "upper_bound": model_def.UPPER_BOUND,
            "min_assets": model_def.MIN_ASSETS,
            "max_assets": model_def.MAX_ASSETS,
            "source": "model.py",
        },
        covariance_metadata={
            "shape": list(sigma.shape),
            "sha256": _covariance_hash(sigma),
            "source": "Team 3 (statistical approach)",
            "covariance_asset_ids_supplied": covariance_asset_ids is not None,
        },
        asset_ids=shared_ids,
        warning_messages=warning_messages,
        error_messages=error_messages,
    )
    if raise_on_failure and status is not ComparisonStatus.COMPLETE:
        raise PortfolioOptimizationError(
            f"Portfolio comparison {status.value}: " + " | ".join(error_messages), comparison)
    return comparison