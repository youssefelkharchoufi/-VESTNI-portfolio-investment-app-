import math

import streamlit as st

from .. import backend, charts, state
from .. import components as K
from .. import config as C
from .. import formatting as F
from ..tables import allocation_rows, overlap
from .portfolio import _sector_map

A_NAME = "Portfolio A (statistical)"
B_NAME = "Portfolio B (machine learning)"


def _comparison(run: dict, label: str):
    cache = st.session_state["comparison_cache"]
    ck = (*run["key"], label)
    if ck in cache:
        return cache[ck], None
    try:
        comp = backend.run_comparison(run["result"], C.EVALUATION_WINDOWS[label])
    except Exception as exc:  # noqa: BLE001
        return None, backend.explain_exception(exc, "Comparison")
    cache[ck] = comp
    return comp, None


def _line_rows(d: dict, field: str, scale: float, step: int) -> list:
    rows = []
    for tag, name in (("portfolio_a", A_NAME), ("portfolio_b", B_NAME)):
        s = d[tag]["series"]
        for i in range(0, len(s["dates"]), step):
            rows.append({"date": s["dates"][i], "value": s[field][i] * scale, "portfolio": name})
        last = len(s["dates"]) - 1
        if last % step:
            rows.append({"date": s["dates"][last], "value": s[field][last] * scale, "portfolio": name})
    return rows


def render() -> None:
    st.title("Portfolio Comparison")
    st.markdown('<p class="pf-lead">Both portfolios share the same covariance matrix, risk aversion, '
                'asset universe and constraints. Only the expected returns differ.</p>',
                unsafe_allow_html=True)

    run = state.current_run()
    if run is None:
        K.empty_state()
        return
    if run["error"] is not None:
        K.run_error(run)
        return

    K.config_strip(run)
    result = run["result"]
    pa, pb = result["portfolio_a"], result["portfolio_b"]

    if result["status"] != "COMPLETE":
        K.notice("error", "The comparison is unavailable.",
                 "It needs a usable solution for both portfolios. No comparison is shown from a single portfolio.")
        for label, p, k in (("Portfolio A", pa, "portfolio_a"), ("Portfolio B", pb, "portfolio_b")):
            if p is None or not p.usable:
                reason = (p.error if p is not None else result["errors"].get(k)) or "No usable solution."
                K.notice("warn", f"{label}:", backend.sanitize(str(reason)))
        return

    same_sigma = pa.covariance_sha256 == pb.covariance_sha256 and pa.risk_aversion == pb.risk_aversion
    if same_sigma:
        K.notice("ok", "Identical conditions confirmed.",
                 f"Both portfolios used the same covariance matrix and λ = {pa.risk_aversion:g}.")
    else:
        K.notice("error", "The two portfolios do not share identical inputs.", "Do not interpret this comparison.")

    # ---- 1. Model-implied (ex ante) ------------------------------------------------
    H = run["horizon"]
    st.markdown("## What each optimization expects")
    st.caption(f"Model-implied figures over {H} trading days, from the expected returns each portfolio was built on.")

    def row(label, fa, fb, a, b, signed_fmt):
        diff = None if a is None or b is None else b - a
        return {"m": label, "a": fa, "b": fb, "d": signed_fmt(diff)}

    pct_d = lambda x: F.NA if x is None else f"{x * 100:+.2f} pp"
    K.table([
        row("Expected return", F.pct(pa.expected_return), F.pct(pb.expected_return),
            pa.expected_return, pb.expected_return, pct_d),
        row("Volatility", F.pct(pa.volatility), F.pct(pb.volatility), pa.volatility, pb.volatility, pct_d),
        row("Variance", F.sci(pa.variance), F.sci(pb.variance), pa.variance, pb.variance,
            lambda x: F.NA if x is None else f"{x:+.3e}"),
        row("Objective value", F.number(pa.objective_value, 6), F.number(pb.objective_value, 6),
            pa.objective_value, pb.objective_value, lambda x: F.number(x, 6, signed=True)),
        row("Selected assets", str(pa.n_selected), str(pb.n_selected), pa.n_selected, pb.n_selected,
            lambda x: F.NA if x is None else f"{x:+d}"),
        row("Solver time", F.seconds(pa.solve_time_seconds), F.seconds(pb.solve_time_seconds),
            pa.solve_time_seconds, pb.solve_time_seconds,
            lambda x: F.NA if x is None else f"{x:+.2f} s"),
    ], [("m", "Metric"), ("a", "Portfolio A"), ("b", "Portfolio B"), ("d", "B − A")])
    st.caption("A higher expected return for one portfolio reflects its inputs, not proof of better results. "
               "The machine-learning forecast is a different estimate of the same future, not a measurement of it.")

    # ---- 2. Holdings -----------------------------------------------------------------
    st.markdown("## Holdings")
    sectors = _sector_map()
    ra = allocation_rows(pa, run["capital"], sectors)
    rb = allocation_rows(pb, run["capital"], sectors)
    ov = overlap(ra, rb)
    K.kpi_row([
        ("Assets in both", str(len(ov["common"])), ", ".join(ov["common"]) or "None", ""),
        ("Only in Portfolio A", str(len(ov["only_a"])), ", ".join(ov["only_a"]) or "None", ""),
        ("Only in Portfolio B", str(len(ov["only_b"])), ", ".join(ov["only_b"]) or "None", ""),
    ])
    wa = {r["ticker"]: r["weight"] for r in ra}
    wb = {r["ticker"]: r["weight"] for r in rb}
    tickers = sorted(set(wa) | set(wb), key=lambda t: -max(wa.get(t, 0), wb.get(t, 0)))
    wrows = []
    for t in tickers:
        wrows.append({"ticker": t, "portfolio": A_NAME, "weight": wa.get(t, 0.0)})
        wrows.append({"ticker": t, "portfolio": B_NAME, "weight": wb.get(t, 0.0)})
    with st.container(border=True):
        K.vega(charts.weights_comparison(wrows, tickers))
    K.table([{"t": t, "s": sectors.get(t, "n/a"), "a": F.pct(wa[t]) if t in wa else "—",
              "b": F.pct(wb[t]) if t in wb else "—"} for t in tickers],
            [("t", "Asset"), ("s", "Sector"), ("a", "Weight in A"), ("b", "Weight in B")])

    # ---- 3. Realized performance --------------------------------------------------
    st.markdown("## Realized historical performance")
    labels = list(C.EVALUATION_WINDOWS)
    label = st.selectbox("Evaluation window", labels, index=labels.index(C.DEFAULT_WINDOW),
                         help="Ends at the last date in the historical dataset.")
    comp, err = _comparison(run, label)
    if err is not None:
        K.run_error({"error": err})
        return

    d = comp.to_dict()
    md = d["metadata"]
    if not md.get("out_of_sample_verified"):
        K.notice("warn", "In-sample evaluation.",
                 "Both portfolios were built from data that include this window, so these results describe "
                 "the past fit of each portfolio and are not out-of-sample evidence of skill.")
    st.caption(f'{md["observation_count"]:,} daily observations from {md["evaluation_start"]} to '
               f'{md["evaluation_end"]}. {md["rebalancing_method"]}')

    metrics_a, metrics_b = d["portfolio_a"]["metrics"], d["portfolio_b"]["metrics"]
    diffs, favours = d["comparison"]["differences"], d["comparison"]["favours"]
    reading = d["comparison"]["interpretation"]
    fav_text = {"A": "Portfolio A", "B": "Portfolio B", "tie": "Tie", None: F.NA}
    K.table([{"m": C.METRIC_LABELS.get(n, n), "a": F.metric_value(n, metrics_a[n]),
              "b": F.metric_value(n, metrics_b[n]), "d": F.metric_delta(n, diffs.get(n)),
              "f": fav_text.get(favours.get(n), F.NA), "r": reading.get(n, "")}
             for n in metrics_a],
            [("m", "Metric"), ("a", "Portfolio A"), ("b", "Portfolio B"), ("d", "A − B"),
             ("f", "Favours"), ("r", "How to read")])
    for tag, name in (("portfolio_a", "Portfolio A"), ("portfolio_b", "Portfolio B")):
        for metric, reason in d[tag]["unavailable_metrics"].items():
            K.notice("warn", f"{name}: {C.METRIC_LABELS.get(metric, metric)} unavailable.", reason)
    st.caption("“Favours” only says which portfolio had the better value on that single metric over this window. "
               "It is not an overall verdict.")

    n = len(d["portfolio_a"]["series"]["dates"])
    step = max(1, math.ceil(n / 1200))
    st.markdown("### Growth of your initial capital")
    with st.container(border=True):
        K.vega(charts.two_line_chart(_line_rows(d, "wealth", run["capital"], step),
                                     f"Value ({C.CURRENCY_CODE})", "$,.0f"))
    st.caption("Hypothetical: fixed target weights restored every trading day, no costs, no taxes.")
    st.markdown("### Drawdown")
    with st.container(border=True):
        K.vega(charts.two_line_chart(_line_rows(d, "drawdown", 1.0, step), "Drawdown", ".0%"))

    # ---- 4. Interpretation and warnings --------------------------------------------
    with st.expander("How to read these results", expanded=True):
        st.markdown(
            "- **Expected** figures are forecasts built into each optimization. **Realized** figures "
            "replay the chosen weights over past data. They answer different questions.\n"
            "- A higher expected return does not make a portfolio better; it reflects the estimator used.\n"
            "- Realized results here are historical and do not guarantee future returns.\n"
            "- The dataset covers current large-cap companies (survivorship bias) and includes two "
            "synthetic assets; both affect the two portfolios alike.")
    if md.get("warnings"):
        st.markdown("### Warnings from the comparison")
        for w in md["warnings"]:
            K.notice("warn", w)
    for note in md.get("data_notes", []):
        K.notice("info", note)
