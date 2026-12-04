import streamlit as st

from .. import backend, charts, state
from .. import components as K
from .. import config as C
from .. import formatting as F
from ..tables import allocation_rows

META = {
    "portfolio_a": {
        "title": "Statistical Portfolio — Portfolio A",
        "subtitle": "Expected returns from Team 3's historical statistics",
        "color": C.COLOR_A,
    },
    "portfolio_b": {
        "title": "Machine Learning Portfolio — Portfolio B",
        "subtitle": "Expected returns from Team 4's machine-learning model",
        "color": C.COLOR_B,
    },
}


@st.cache_data(show_spinner=False)
def _sector_map() -> dict:
    universe = backend.load_universe()
    if universe is None or "sector" not in universe.columns:
        return {}
    return {str(t): str(s) for t, s in universe["sector"].items()}


def _status_label(p) -> str:
    return p.status.value.replace("_", " ").title()


def render(key: str) -> None:
    meta = META[key]
    run = state.current_run()
    K.identity(meta["title"], meta["subtitle"], meta["color"])

    if run is None:
        K.empty_state()
        return
    if run["error"] is not None:
        K.run_error(run)
        return

    K.config_strip(run)
    result = run["result"]
    p = result[key]
    err = result["errors"].get(key)

    # --- No result at all (model build failed or unexpected exception) ----------
    if p is None:
        K.notice("error", "This portfolio could not be optimized.",
                 "The optimizer stopped before producing a result.")
        with st.expander("Technical details"):
            st.code(backend.sanitize(err or "No details were returned."))
        return

    # --- Status row: always shown, never reports success unless usable ----------
    solver_ok = p.status.value == "OPTIMAL" and p.optimality_proven and p.usable
    K.kpi_row([
        ("Optimization status", _status_label(p), "Reported by CPLEX", ""),
        ("Usable solution", "Yes" if p.usable else "No",
         "Passed post-solve checks" if p.usable else "No result is shown", "pos" if p.usable else "neg"),
        ("Optimality", "Proven" if p.optimality_proven else "Not proven",
         f"MIP gap {F.pct(p.mip_gap, 4)}" if p.mip_gap is not None else None, "pos" if solver_ok else ""),
    ])

    if not p.usable:
        K.notice("error", "No usable solution.", p.error or "The solver did not return a validated portfolio.")
        for w in p.warning_messages:
            K.notice("warn", w)
        return
    if not p.optimality_proven:
        K.notice("warn", "Optimality was not proven.",
                 "The solution is feasible but the solver did not confirm it is optimal.")

    capital = run["capital"]
    H = run["horizon"]

    st.markdown("## Key indicators")
    K.kpi_row([
        (f"Expected return ({H} days)", F.pct(p.expected_return), "Model-implied, w′μ", ""),
        (f"Volatility ({H} days)", F.pct(p.volatility), "√(w′Σw)", ""),
        ("Variance", F.sci(p.variance), "w′Σw", ""),
        ("Objective value", F.number(p.objective_value, 6), f"λ = {run['lam']:g}", ""),
    ])
    K.kpi_row([
        ("Selected assets", str(p.n_selected), None, ""),
        ("Solver time", F.seconds(p.solve_time_seconds), None, ""),
        ("Initial capital", F.money(capital), C.CURRENCY_CODE, ""),
        ("Risk aversion λ", f"{run['lam']:g}", C.RISK_PROFILES[run["risk"]]["label"], ""),
    ])

    rows = allocation_rows(p, capital, _sector_map())

    st.markdown("## Allocation")
    c1, c2 = st.columns(2, gap="large")
    chart_rows = [{"ticker": r["ticker"], "weight": r["weight"], "rank": r["rank"]} for r in rows]
    with c1:
        with st.container(border=True):
            st.markdown("**Portfolio composition**")
            K.vega(charts.allocation_donut(chart_rows))
    with c2:
        with st.container(border=True):
            st.markdown("**Assets ranked by weight**")
            K.vega(charts.ranked_bars(chart_rows, meta["color"]))

    st.markdown("## Asset allocation")
    K.table(
        [{"rank": str(r["rank"]), "ticker": r["ticker"], "sector": r["sector"],
          "weight": F.pct(r["weight"]), "amount": F.money(r["amount"], 2)} for r in rows],
        [("rank", "Rank"), ("ticker", "Asset"), ("sector", "Sector"),
         ("weight", "Weight"), ("amount", f"Amount ({C.CURRENCY_CODE})")],
    )
    st.caption(f"Amounts = initial capital ({F.money(capital)}) × weight. They are an illustration, "
               "not an order to trade.")

    if key == "portfolio_a":
        s = result["statistics"]
        st.markdown("## Statistical estimation details")
        K.kpi_row([
            ("Observations used", f'{s["n_obs"]:,}', "Daily returns", ""),
            ("History", f'{s["start"].date()} to {s["end"].date()}', None, ""),
            ("Covariance method", str(s["method"]).replace("_", " ").title(), "Scaled to the horizon", ""),
        ])
    else:
        _ml_section(result, H)

    if p.warning_messages:
        st.markdown("## Solver warnings")
        for w in p.warning_messages:
            K.notice("warn", w)

    with st.expander("Post-solve validation and solver diagnostics"):
        if p.validation is not None:
            st.write(f'Independent post-solve checks passed: **{p.validation["passed"]}**')
            K.table([{"c": name.replace("_", " ").capitalize(), "r": "Pass" if ok else "Fail"}
                     for name, ok in p.validation["checks"].items()], [("c", "Check"), ("r", "Result")])
        st.write(f"Solver status: {p.solver_status_text or 'n/a'} (code {p.solver_status_code}) · "
                 f"nodes processed: {p.nodes_processed if p.nodes_processed is not None else 'n/a'} · "
                 f"best bound: {F.number(p.best_bound, 6)}")
        st.write(f"Covariance matrix fingerprint (SHA-256, shared by both portfolios): "
                 f"`{(p.covariance_sha256 or 'n/a')[:16]}…`")


def _ml_section(result: dict, H: int) -> None:
    ml = result["ml"]
    meta = ml.get("metadata", {})
    st.markdown("## Machine-learning prediction details")
    if not ml.get("available"):
        K.notice("warn", "Team 4 metadata is unavailable.", ml.get("note") or "")
        return
    pred_date = meta.get("prediction_date", "n/a")
    K.kpi_row([
        ("Prediction date", str(pred_date), "Last date in the dataset used", ""),
        ("Prediction horizon", f'{meta.get("prediction_horizon_trading_days", H)} trading days', None, ""),
        ("Selected model", str(meta.get("model_name", "n/a")), f'Version {meta.get("model_version", "n/a")}', ""),
    ])
    for w in ml["warnings"]:
        K.notice("warn", w)
    synth = meta.get("synthetic_tickers_in_output") or []
    if synth:
        K.notice("info", "Synthetic assets in the universe:", ", ".join(map(str, synth)) +
                 ". Their prices are simulated, not market data.")
    st.caption("Predictions are model outputs as of the date above. They are not live market forecasts.")
