"""Thin adapter between Streamlit and the existing backend (app.py).

No financial calculation lives here. It ensures the project root is on
sys.path so app.py and its Team 3/4/5 dependencies resolve from any working
directory, imports app.py lazily, and translates exceptions into clear
investor-facing messages.
"""
from __future__ import annotations

import importlib
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import config as C

log = logging.getLogger("vestni.frontend")

_FRONTEND_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = Path(__file__).resolve().parents[3]


def _ensure_import_paths() -> None:
    """Allow running `streamlit run streamlit_app.py` without external PYTHONPATH."""
    for path in (_FRONTEND_ROOT, _REPO_ROOT):
        text = str(path)
        if path.exists() and text not in sys.path:
            sys.path.insert(0, text)


@dataclass
class UserError:
    title: str
    message: str
    technical: str = ""
    stage: str = ""


def _backend():
    _ensure_import_paths()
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
    """Map an exception to a clear message. The traceback is only logged."""
    original = getattr(exc, "original", exc)
    stage = stage or getattr(exc, "stage", "")
    log.error("Pipeline failure at stage %r", stage, exc_info=exc)
    name = type(original).__name__
    technical = sanitize(f"{name}: {original}")

    if isinstance(original, ImportError):
        return UserError(
            "A required component is not available",
            "The optimization engine (IBM CPLEX / DOcplex) or a required package "
            "could not be loaded. Verify the environment dependencies and restart.",
            technical,
            stage,
        )
    if name in ("ComparisonInputError", "MetricUnavailableError"):
        return UserError(
            "Portfolio comparison is unavailable",
            "The comparison engine could not evaluate this historical window for the current portfolios.",
            technical,
            stage,
        )
    if isinstance(original, FileNotFoundError):
        return UserError(
            "A required data file is missing",
            "The historical returns, machine-learning dataset, or asset universe file "
            "could not be located in the project directories.",
            technical,
            stage,
        )
    if name == "HorizonError":
        return UserError(
            "Unsupported investment horizon",
            "The selected horizon is outside the validated range supported by the prediction model.",
            technical,
            stage,
        )
    if name in ("IntegrationError", "DataIntegrityError"):
        return UserError(
            "Market dataset validation failed",
            "The underlying dataset did not match the expected 112-asset universe or integrity checks.",
            technical,
            stage,
        )
    if stage == "Team 3 statistics":
        return UserError(
            "Statistical estimation failed",
            "Expected returns or covariance estimates could not be computed for the selected horizon.",
            technical,
            stage,
        )
    if stage == "Input alignment":
        return UserError(
            "Asset alignment failed",
            "Asset identifiers across datasets could not be aligned consistently.",
            technical,
            stage,
        )
    return UserError(
        "Portfolio generation could not be completed",
        "An unexpected issue occurred while running the portfolio engine. Technical details were logged.",
        technical,
        stage,
    )


def get_supported_horizons() -> dict:
    """Validated ML horizons; falls back to the documented grid if unavailable."""
    try:
        result = _backend().get_supported_horizons()
        result["source"] = "ml_module"
        return result
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not read supported horizons: %s", exc)
        return {
            "min": min(C.FALLBACK_HORIZONS),
            "max": max(C.FALLBACK_HORIZONS),
            "validated": list(C.FALLBACK_HORIZONS),
            "source": "fallback",
        }


def load_universe():
    try:
        return _backend().load_universe_metadata()
    except Exception as exc:  # noqa: BLE001
        log.warning("Universe metadata unavailable: %s", exc)
        return None


def run_pipeline(
    horizon: int,
    risk_aversion: float,
    progress: Optional[Callable[[float, str], None]] = None,
) -> dict:
    return _backend().run_frontend_pipeline(horizon, risk_aversion, progress=progress)


def run_comparison(pipeline_result: dict, evaluation_days):
    return _backend().run_frontend_comparison(pipeline_result, evaluation_days)


def model_settings():
    """Bounds and cardinality limits defined in model.py (None if unavailable)."""
    try:
        _ensure_import_paths()
        m = importlib.import_module("model")
        return {
            "min_assets": m.MIN_ASSETS,
            "max_assets": m.MAX_ASSETS,
            "lower_bound": m.LOWER_BOUND,
            "upper_bound": m.UPPER_BOUND,
            "n_assets": m.N_ASSETS,
        }
    except Exception as exc:  # noqa: BLE001
        log.warning("model.py settings unavailable: %s", exc)
        return None
