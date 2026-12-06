"""Screens 2 & 3 — Statistical Portfolio (A) and ML Portfolio (B)."""
from __future__ import annotations

import streamlit as st

from .. import backend, charts, state
from .. import components as K
from .. import config as C
from .. import formatting as F
from ..tables import allocation_rows


def _meta_for(key: str, mode: str) -> dict:
    pal = C.palette(mode)
    if key == "portfolio_a":
        return {
            "title": "Statistical Portfolio",
            "subtitle": "Portfolio A · Optimized using historical statistical expected returns",
            "color": pal["color_a"],
            "role": "a",
            "accent": "accent-blue",
        }
    return {
        "title": "ML Portfolio",
        "subtitle": "Portfolio B · Optimized using machine-learning expected return forecasts",
        "color": pal["color_b"],
        "role": "b",
        "accent": "accent-gold",
    }


@st.cache_data(show_spinner=False)
def _sector_map() -> dict:
    universe = backend.load_universe()
    if universe is None or "sector" not in universe.columns:
        return {}
    return {str(t): str(s) for t, s in universe["sector"].items()}


def _status_badge(p) -> tuple[str, str]:
    label = p.status.value.replace("_", " ").title()
    if p.usable and p.optimality_proven:
        return f"{label} · Proven", "ok"
    if p.usable:
        return f"{label} · Feasible", "warn"
    return label, "err"


def render(key: str) -> None:
    mode = state.theme_mode()
    meta = _meta_for(key, mode)
    run = state.current_run()

    if state.has_results() and run is not None:
        pill = f'{run["horizon"]}d · {run["risk"]} Risk · {F.money(run["capital"])} {C.CURRENCY_CODE}'
        K.brand_header(status_text=pill, active=True)
    else:
        K.brand_header(status_text="No active portfolio", active=False)

    if run is None or run.get("result") is None:
        K.portfolio_header(meta["title"], meta["subtitle"], meta["color"], "Awaiting generation", "warn")
        if run and run.get("error") is not None:
            K.run_error(run)
        else:
            K.empty_state()
        return

    result = run["result"]
    p = result.get(key)
    err = result.get("errors", {}).get(key)

    if p is None:
        K.portfolio_header(meta["title"], meta["subtitle"], meta["color"], "Unavailable", "err")
        K.config_strip(run)
        K.notice(
            "error",
            "This portfolio could not be generated.",
            "The optimization engine stopped before returning a solution.",
        )
        with st.expander("Developer diagnostics"):
            st.code(backend.sanitize(err or "No technical details returned."))
        return

    badge_text, badge_tone = _status_badge(p)
    K.portfolio_header(meta["title"], meta["subtitle"], meta["color"], badge_text, badge_tone)
    K.config_strip(run)

    if not p.usable:
        K.notice(
            "error",
            "No usable portfolio solution.",
            p.error or "The optimizer did not return a portfolio that passed post-solve validation.",
        )
        for w in p.warning_messages:
            K.notice("warn", w)
        return

    if not p.optimality_proven:
        K.notice(
            "warn",
            "Optimality not proven within solver limits.",
            "The displayed allocation is feasible and validated, though global optimality was not proven.",
        )

    capital = float(run["capital"])
    H = int(run["horizon"])
    animate = state.should_animate((key, run["key"], capital, id(result)))

    # ---- Top-level KPI Cards -------------------------------------------------
    K.kpi_row(
        [
            (
                f"Expected Return ({H}d)",
                F.pct(p.expected_return),
                f"Model-implied cumulative return over {H} trading days",
                "gold" if key == "portfolio_b" else "",
                meta["accent"],
            ),
            (
                f"Portfolio Volatility ({H}d)",
                F.pct(p.volatility),
                f"Horizon standard deviation over {H} trading days",
                "",
                meta["accent"],
            ),
            (
                "Investment Capital",
                F.money(capital),
                f"{C.CURRENCY_CODE} allocated across holdings",
                "",
                meta["accent"],
            ),
            (
                "Selected Assets",
                str(p.n_selected),
                "Active positions in portfolio",
                "",
                meta["accent"],
            ),
        ],
        animate=animate,
    )

    K.substrip([
        ("Portfolio Variance (w'Σw)", F.sci(p.variance)),
        ("Objective Value", F.number(p.objective_value, 6)),
        ("Risk Aversion (λ)", f"{run['lam']:g} ({C.RISK_PROFILES[run['risk']]['label']})"),
        ("Optimization Time", F.seconds(p.solve_time_seconds)),
    ])

    rows = allocation_rows(p, capital, _sector_map())
    chart_rows = [
        {
            "ticker": r["ticker"],
            "weight": r["weight"],
            "amount": r["amount"],
            "sector": r["sector"],
            "rank": r["rank"],
        }
        for r in rows
    ]

    # ---- Visual Analytics (Animated SVG Charts) ------------------------------
    st.markdown("## Allocation & Weight Distribution")
    c_left, c_right = st.columns([1.0, 1.25], gap="large")
    with c_left:
        with st.container(border=True):
            st.markdown("**Portfolio Allocation**")
            charts.render_allocation_donut(chart_rows, mode=mode, animate=animate)
    with c_right:
        with st.container(border=True):
            st.markdown("**Asset Weight Distribution**")
            charts.render_ranked_bars(chart_rows, color_role=meta["role"], mode=mode, animate=animate)

    # ---- Holdings Table ------------------------------------------------------
    st.markdown("## Portfolio Holdings")
    table_rows = [
        {
            "ticker": r["ticker"],
            "sector": r["sector"],
            "weight": F.pct(r["weight"]),
            "amount": F.money(r["amount"], 2),
        }
        for r in rows
    ]
    K.table(
        table_rows,
        [
            ("ticker", "Asset / Ticker"),
            ("sector", "Sector"),
            ("weight", "Portfolio Weight"),
            ("amount", f"Investment Allocation ({C.CURRENCY_CODE})"),
        ],
        numeric_cols=("weight", "amount"),
        animate=animate,
    )
    total_w = sum(r["weight"] for r in rows)
    total_amt = sum(r["amount"] for r in rows)
    st.caption(
        f"Total allocated: {F.pct(total_w)} ({F.money(total_amt, 2)} {C.CURRENCY_CODE}). "
        "Dollar figures are calculated from actual solver weights × capital for illustration only."
    )

    # ---- Provenance & Material Warnings -------------------------------------
    if key == "portfolio_a":
        s = result["statistics"]
        st.markdown("## Data Provenance")
        K.substrip([
            ("Observations Used", f'{s["n_obs"]:,} daily returns'),
            ("Historical Window", f'{s["start"].date()} to {s["end"].date()}'),
            ("Covariance Method", f'{str(s["method"]).replace("_", " ").title()} ({H}d horizon)'),
        ])
    else:
        _render_ml_provenance(result, H)

    if p.warning_messages:
        st.markdown("## Solver Notices")
        for w in p.warning_messages:
            K.notice("warn", w)

    with st.expander("Solver & Validation Diagnostics"):
        if p.validation is not None:
            st.write(f'Post-solve validation checks passed: **{p.validation["passed"]}**')
            K.table(
                [
                    {"c": name.replace("_", " ").capitalize(), "r": "Pass" if ok else "Fail"}
                    for name, ok in p.validation["checks"].items()
                ],
                [("c", "Validation Check"), ("r", "Status")],
            )
        mip_txt = F.pct(p.mip_gap, 4) if p.mip_gap is not None else "n/a"
        st.write(
            f"Solver status: {p.solver_status_text or 'n/a'} (code {p.solver_status_code}) · "
            f"MIP gap: {mip_txt} · Nodes: {p.nodes_processed if p.nodes_processed is not None else 'n/a'} · "
            f"Best bound: {F.number(p.best_bound, 6)}"
        )
        st.write(f"Shared covariance SHA-256: `{(p.covariance_sha256 or 'n/a')[:16]}…`")


def _render_ml_provenance(result: dict, horizon_days: int) -> None:
    ml = result.get("ml", {})
    meta = ml.get("metadata", {})
    st.markdown("## Model Provenance & Data Disclosures")

    if not ml.get("available"):
        K.notice("warn", "Model metadata unavailable.", ml.get("note") or "")
        return

    pred_date = meta.get("prediction_date", "n/a")
    K.substrip([
        ("Prediction As-Of Date", str(pred_date)),
        ("Prediction Horizon", f'{meta.get("prediction_horizon_trading_days", horizon_days)} trading days'),
        ("Selected Model", f'{meta.get("model_name", "n/a")} (v{meta.get("model_version", "n/a")})'),
    ])

    for w in ml.get("warnings", []):
        K.notice("warn", "Data disclosure:", w)

    synth = meta.get("synthetic_tickers_in_output") or []
    if synth and not any("SYN" in w for w in ml.get("warnings", [])):
        K.notice(
            "info",
            "Synthetic assets in universe:",
            f"{', '.join(map(str, synth))} contain simulated price series rather than live market data.",
        )
    st.caption(
        "Machine-learning forecasts are evaluated as of the dataset's last recorded date above and "
        "do not guarantee future returns."
    )
