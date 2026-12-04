"""Session-state helpers: draft configuration, the run that produced results,
and caches keyed by the inputs that actually change the optimization."""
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
    ss.setdefault("run", None)             # dict describing the displayed run
    ss.setdefault("run_cache", OrderedDict())      # (horizon, lambda) -> pipeline result
    ss.setdefault("comparison_cache", {})  # (horizon, lambda, window) -> comparison
    ss.setdefault("running", False)
    ss.setdefault("run_requested", None)


def draft() -> dict:
    ss = st.session_state
    return {"horizon": ss["draft_horizon"], "risk": ss["draft_risk"],
            "capital": ss["draft_capital"]}


def lam_for(risk: str) -> float:
    return C.RISK_PROFILES[risk]["lambda"]


def current_run() -> Optional[dict]:
    return st.session_state.get("run")


def has_results() -> bool:
    run = current_run()
    return bool(run and run.get("result") is not None)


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
        diffs.append("initial capital")
    return diffs


def cache_run(key, result) -> None:
    cache = st.session_state["run_cache"]
    cache[key] = result
    cache.move_to_end(key)
    while len(cache) > MAX_CACHED_RUNS:
        old_key, _ = cache.popitem(last=False)
        for ck in [k for k in st.session_state["comparison_cache"] if k[:2] == old_key]:
            del st.session_state["comparison_cache"][ck]
