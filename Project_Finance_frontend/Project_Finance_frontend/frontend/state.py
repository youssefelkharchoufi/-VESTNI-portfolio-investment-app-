"""Session-state helpers: draft configuration, active run, UI theme, and caches."""
from __future__ import annotations

from collections import OrderedDict
from typing import Optional

import streamlit as st

from . import config as C

MAX_CACHED_RUNS = 4


def init() -> None:
    ss = st.session_state
    ss.setdefault("draft_horizon", C.DEFAULT_HORIZON)
    ss.setdefault("draft_risk", "Medium")
    ss.setdefault("draft_capital", C.DEFAULT_CAPITAL)
    ss.setdefault("run", None)                 # active run record
    ss.setdefault("run_cache", OrderedDict())  # (horizon, lambda) -> pipeline result
    ss.setdefault("comparison_cache", {})      # (horizon, lambda, window) -> comparison
    ss.setdefault("running", False)
    ss.setdefault("run_requested", None)
    ss.setdefault("navigate_to", None)
    ss.setdefault("theme_mode", C.DEFAULT_THEME)
    ss.setdefault("sidebar_pinned", False)
    ss.setdefault("intro_shown", False)
    ss.setdefault("animated_views", set())


def theme_mode() -> str:
    mode = st.session_state.get("theme_mode", C.DEFAULT_THEME)
    return mode if mode in C.THEMES else C.DEFAULT_THEME


def toggle_theme() -> None:
    st.session_state["theme_mode"] = "light" if theme_mode() == "dark" else "dark"


def toggle_sidebar_pin() -> None:
    st.session_state["sidebar_pinned"] = not bool(st.session_state.get("sidebar_pinned", False))


def should_animate(view_token: tuple) -> bool:
    """Return True only the first time a specific (view, run, window) is rendered,
    so animations do not replay on unrelated reruns or theme switches."""
    seen = st.session_state.setdefault("animated_views", set())
    if view_token in seen:
        return False
    seen.add(view_token)
    return True


def draft() -> dict:
    ss = st.session_state
    return {
        "horizon": ss["draft_horizon"],
        "risk": ss["draft_risk"],
        "capital": ss["draft_capital"],
    }


def lam_for(risk: str) -> float:
    return C.RISK_PROFILES[risk]["lambda"]


def current_run() -> Optional[dict]:
    return st.session_state.get("run")


def has_portfolio(key: str) -> bool:
    """True when `key` ('portfolio_a' or 'portfolio_b') has a usable result."""
    run = current_run()
    if not run:
        return False
    res = run.get("result")
    if not res:
        return False
    p = res.get(key)
    return bool(p is not None and getattr(p, "usable", False))


def has_results() -> bool:
    """True once at least one portfolio has a usable generated result."""
    return has_portfolio("portfolio_a") or has_portfolio("portfolio_b")


def can_compare() -> bool:
    """True only when both portfolios produced usable solutions."""
    run = current_run()
    return bool(
        run
        and run.get("result")
        and run["result"].get("status") == "COMPLETE"
        and has_portfolio("portfolio_a")
        and has_portfolio("portfolio_b")
    )


def accessible_keys() -> set[str]:
    """Page keys accessible given the current generation state."""
    keys = {"home"}
    if has_portfolio("portfolio_a"):
        keys.add("stat")
    if has_portfolio("portfolio_b"):
        keys.add("ml")
    if can_compare():
        keys.add("compare")
    return keys


def stale_fields() -> list:
    """Names of draft inputs that differ from those used for the displayed run."""
    run = current_run()
    if not run:
        return []
    d = draft()
    diffs = []
    if d["horizon"] != run["horizon"]:
        diffs.append("investment horizon")
    if d["risk"] != run["risk"]:
        diffs.append("risk tolerance")
    if float(d["capital"] or 0) != float(run["capital"]):
        diffs.append("investment capital")
    return diffs


def cache_run(key, result) -> None:
    cache = st.session_state["run_cache"]
    cache[key] = result
    cache.move_to_end(key)
    while len(cache) > MAX_CACHED_RUNS:
        old_key, _ = cache.popitem(last=False)
        for ck in [k for k in st.session_state["comparison_cache"] if k[:2] == old_key]:
            del st.session_state["comparison_cache"][ck]
