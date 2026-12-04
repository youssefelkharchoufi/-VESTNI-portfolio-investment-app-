"""Thin adapter between Streamlit and the existing backend (app.py).

No financial calculation lives here.  It imports app.py lazily, translates
exceptions into user-readable messages and keeps technical detail out of the UI.
"""
from __future__ import annotations

import importlib
import logging
import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from . import config as C

log = logging.getLogger("project_finance.frontend")


@dataclass
class UserError:
    title: str
    message: str
    technical: str = ""
    stage: str = ""


def _backend():
    return importlib.import_module("app")


def sanitize(text: str) -> str:
    """Remove absolute paths from technical text."""
    try:
        base = str(_backend().BASE_DIR)
        text = text.replace(base, "<project>")
    except Exception:
        pass
    text = re.sub(r"([A-Za-z]:)?[\\/](?:[\w .\-]+[\\/])+([\w .\-]+)", r"<path>/\2", text)
    return text


def explain_exception(exc: BaseException, stage: str = "") -> UserError:
    """Map an exception to a clear message.  The traceback is only logged."""
    original = getattr(exc, "original", exc)
    stage = stage or getattr(exc, "stage", "")
    log.error("Pipeline failure at stage %r", stage, exc_info=exc)
    name = type(original).__name__
    technical = sanitize(f"{name}: {original}")

    if isinstance(original, ImportError):
        return UserError(
            "A required component is not installed",
            "The optimizer (IBM CPLEX / DOcplex) or another dependency could not be "
            "loaded. Install the packages listed in requirements.txt and restart.",
            technical, stage)
    if name in ("ComparisonInputError", "MetricUnavailableError"):
        return UserError(
            "The realized-performance comparison is unavailable",
            "The comparison module rejected the inputs for this evaluation window.",
            technical, stage)
    if isinstance(original, FileNotFoundError):
        return UserError(
            "A required data file is missing",
            "The historical returns, the machine-learning workbook or the universe "
            "file could not be found in the project folders.",
            technical, stage)
    if name == "HorizonError":
        return UserError(
            "Unsupported investment horizon",
            "The machine-learning model does not support this horizon. "
            "Choose another one.", technical, stage)
    if name in ("IntegrationError", "DataIntegrityError"):
        return UserError(
            "Machine-learning data problem",
            "The machine-learning dataset does not match the 112-asset universe "
            "or failed its integrity checks.", technical, stage)
    if stage == "Team 3 statistics":
        return UserError(
            "Statistical estimation failed",
            "The expected returns or covariance matrix could not be estimated "
            "(for example missing data or an invalid covariance matrix).",
            technical, stage)
    if stage == "Input alignment":
        return UserError(
            "Asset alignment failed",
            "The asset identifiers or ordering of the inputs are inconsistent.",
            technical, stage)
    return UserError(
        "The calculation could not be completed",
        "An unexpected error occurred. The details were logged for the developers.",
        technical, stage)


def get_supported_horizons() -> dict:
    """Validated ML horizons; falls back to Team 4's documented grid."""
    try:
        result = _backend().get_supported_horizons()
        result["source"] = "ml_module"
        return result
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not read supported horizons: %s", exc)
        return {"min": min(C.FALLBACK_HORIZONS), "max": max(C.FALLBACK_HORIZONS),
                "validated": list(C.FALLBACK_HORIZONS), "source": "fallback"}


def load_universe():
    try:
        return _backend().load_universe_metadata()
    except Exception as exc:  # noqa: BLE001
        log.warning("Universe metadata unavailable: %s", exc)
        return None


def run_pipeline(horizon: int, risk_aversion: float,
                 progress: Optional[Callable[[float, str], None]] = None) -> dict:
    return _backend().run_frontend_pipeline(horizon, risk_aversion, progress=progress)


def run_comparison(pipeline_result: dict, evaluation_days):
    return _backend().run_frontend_comparison(pipeline_result, evaluation_days)


def model_settings():
    """Bounds and cardinality limits defined in model.py (None if unavailable)."""
    try:
        m = importlib.import_module("model")
        return {"min_assets": m.MIN_ASSETS, "max_assets": m.MAX_ASSETS,
                "lower_bound": m.LOWER_BOUND, "upper_bound": m.UPPER_BOUND,
                "n_assets": m.N_ASSETS}
    except Exception as exc:  # noqa: BLE001
        log.warning("model.py settings unavailable: %s", exc)
        return None
