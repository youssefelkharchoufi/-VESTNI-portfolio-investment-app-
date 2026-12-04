"""Pure formatting and presentation arithmetic (unit-tested, no Streamlit)."""
from __future__ import annotations

import math
from typing import Iterable, List, Optional

from . import config as C

NA = "n/a"


def _ok(x) -> bool:
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def pct(x: Optional[float], digits: int = 2, signed: bool = False) -> str:
    if not _ok(x):
        return NA
    return f"{x * 100:+.{digits}f}%" if signed else f"{x * 100:.{digits}f}%"


def number(x: Optional[float], digits: int = 4, signed: bool = False) -> str:
    if not _ok(x):
        return NA
    return f"{x:+,.{digits}f}" if signed else f"{x:,.{digits}f}"


def sci(x: Optional[float], digits: int = 3) -> str:
    return NA if not _ok(x) else f"{x:.{digits}e}"


def money(x: Optional[float], digits: int = 0) -> str:
    if not _ok(x):
        return NA
    sign = "-" if x < 0 else ""
    return f"{sign}{C.CURRENCY_SYMBOL}{abs(x):,.{digits}f}"


def seconds(x: Optional[float]) -> str:
    return NA if not _ok(x) else f"{x:.2f} s"


def metric_value(name: str, x: Optional[float]) -> str:
    kind = C.METRIC_KIND.get(name, "ratio")
    return pct(x) if kind == "pct" else number(x, 2)


def metric_delta(name: str, x: Optional[float]) -> str:
    kind = C.METRIC_KIND.get(name, "ratio")
    if not _ok(x):
        return NA
    return f"{x * 100:+.2f} pp" if kind == "pct" else number(x, 2, signed=True)


def validate_capital(value) -> Optional[str]:
    """Return an error message, or None if the capital is valid."""
    if value is None or isinstance(value, bool):
        return "Enter your initial capital."
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "Initial capital must be a number."
    if not math.isfinite(v):
        return "Initial capital must be a finite number."
    if v <= 0:
        return "Initial capital must be greater than zero."
    if v > C.MAX_CAPITAL:
        return "Initial capital is too large."
    return None


def validate_configuration(horizon, risk_profile, capital, supported: Iterable[int]) -> List[str]:
    """All problems with a configuration; empty list means it can be run."""
    errors: List[str] = []
    supported = list(supported)
    if horizon is None or isinstance(horizon, bool) or horizon not in supported:
        errors.append("Choose one of the supported investment horizons.")
    if risk_profile not in C.RISK_PROFILES:
        errors.append("Choose a risk tolerance.")
    cap_error = validate_capital(capital)
    if cap_error:
        errors.append(cap_error)
    return errors


def allocate_capital(weights: Iterable[float], capital: float) -> List[float]:
    """Monetary amount per weight: capital x weight."""
    return [float(w) * float(capital) for w in weights]
