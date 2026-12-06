"""Screen 4 — VESTNI Portfolio Comparison."""
from __future__ import annotations

import html
import math

import streamlit as st

from .. import backend, charts, state
from .. import components as K
from .. import config as C
from .. import formatting as F
from ..tables import allocation_rows, overlap
from .portfolio import _sector_map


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


def _sampled_series(d: dict, field: str, scale: float, step: int) -> tuple[list[str], list[float], list[float]]:
    sa = d["portfolio_a"].get("series") or {}
    sb = d["portfolio_b"].get("series") or {}
    dates = sa.get("dates") or []
    va = sa.get(field) or []
    vb = sb.get(field) or []
    n = min(len(dates), len(va), len(vb))
    if n == 0:
        return [], [], []

    idxs = list(range(0, n, step))
    if idxs[-1] != n - 1:
        idxs.append(n - 1)
    return (
        [dates[i] for i in idxs],
        [float(va[i]) * scale for i in idxs],
        [float(vb[i]) * scale for i in idxs],
    )


def _cmp_card_html(title: str, val_a: str, val_b: str, delta_text: str) -> str:
    return (
        f'<div class="v-cmp-card">'
        f'<div class="v-cmp-title">{html.escape(title)}</div>'
        f'<div class="v-cmp-pair">'
        f'<div class="v-cmp-side"><div class="tag a">A · Statistical</div>'
        f'<div class="num">{html.escape(val_a)}</div></div>'
        f'<div class="v-cmp-side"><div class="tag b">B · ML</div>'
        f'<div class="num">{html.escape(val_b)}</div></div>'
        f'</div>'
        f'<div class="v-cmp-delta">{html.escape(delta_text)}</div>'
        f'</div>'
    )


def _render_insights(pa, pb, ov: dict, comp_dict: dict | None, horizon: int) -> None:
    cards = []

    if pa.expected_return is not None and pb.expected_return is not None:
        diff_er = pb.expected_return - pa.expected_return
        if abs(diff_er) < 1e-12:
            body = f"Both strategies project virtually identical {horizon}-day expected returns ({F.pct(pa.expected_return)})."
        elif diff_er > 0:
            body = (
                f"Portfolio B (ML) projects a higher {horizon}-day expected return "
                f"({F.pct(pb.expected_return)} vs {F.pct(pa.expected_return)}, {diff_er * 100:+.2f} pp)."
            )
        else:
            body = (
                f"Portfolio A (Statistical) projects a higher {horizon}-day expected return "
                f"({F.pct(pa.expected_return)} vs {F.pct(pb.expected_return)}, {-diff_er * 100:+.2f} pp)."
            )
        cards.append(("Expected Return Trade-Off", body, "Model-implied from each strategy's return forecast."))

    if pa.volatility is not None and pb.volatility is not None:
        diff_vol = pb.volatility - pa.volatility
        if abs(diff_vol) < 1e-12:
            body = f"Both portfolios exhibit nearly identical {horizon}-day model volatility ({F.pct(pa.volatility)})."
        elif diff_vol < 0:
            body = (
                f"Portfolio B (ML) carries lower {horizon}-day model volatility "
                f"({F.pct(pb.volatility)} vs {F.pct(pa.volatility)}, {diff_vol * 100:+.2f} pp)."
            )
        else:
            body = (
                f"Portfolio A (Statistical) carries lower {horizon}-day model volatility "
                f"({F.pct(pa.volatility)} vs {F.pct(pb.volatility)}, {-diff_vol * 100:+.2f} pp)."
            )
        cards.append(("Portfolio Volatility", body, "Measured under the shared covariance matrix."))

    n_common = len(ov["common"])
    n_only_a = len(ov["only_a"])
    n_only_b = len(ov["only_b"])
    if n_common == 0:
        alloc_body = (
            f"The two strategies hold completely distinct sets of assets "
            f"({n_only_a} unique to A, {n_only_b} unique to B)."
        )
    else:
        alloc_body = (
            f"{n_common} asset(s) appear in both portfolios ({', '.join(ov['common'])}), "
            f"with {n_only_a} unique to Statistical and {n_only_b} unique to ML."
        )
    cards.append(("Holdings Overlap", alloc_body, "Differences stem solely from return expectations."))

    if comp_dict is not None:
        ma = comp_dict["portfolio_a"]["metrics"]
        mb = comp_dict["portfolio_b"]["metrics"]
        md = comp_dict["metadata"]
        ra_ret, rb_ret = ma.get("realized_return"), mb.get("realized_return")
        sa, sb = ma.get("sharpe_ratio"), mb.get("sharpe_ratio")
        if ra_ret is not None and rb_ret is not None:
            leader = "Portfolio A (Statistical)" if ra_ret >= rb_ret else "Portfolio B (ML)"
            sharpe_part = (
                f" Sharpe ratios: {F.number(sa, 2)} (A) vs {F.number(sb, 2)} (B)."
                if sa is not None and sb is not None
                else ""
            )
            oos_note = (
                "Out-of-sample window."
                if md.get("out_of_sample_verified")
                else "In-sample historical replay (not independent out-of-sample evidence)."
            )
            cards.append((
                "Historical Replay",
                f"Over {md['evaluation_start']} to {md['evaluation_end']}, {leader} recorded higher "
                f"cumulative realized return ({F.pct(ra_ret)} vs {F.pct(rb_ret)}).{sharpe_part}",
                oos_note,
            ))

    blocks = "".join(
        f'<div class="v-insight"><div class="k">{html.escape(k)}</div>'
        f'<div class="body">{html.escape(b)}</div>'
        f'<div class="note">{html.escape(n)}</div></div>'
        for k, b, n in cards
    )
    st.markdown(f'<div class="v-insight-grid v-reveal v-delay-2">{blocks}</div>', unsafe_allow_html=True)


def render() -> None:
    mode = state.theme_mode()
    pal = C.palette(mode)
    run = state.current_run()

    if state.has_results() and run is not None:
        pill = f'{run["horizon"]}d · {run["risk"]} Risk · {F.money(run["capital"])} {C.CURRENCY_CODE}'
        K.brand_header(status_text=pill, active=True)
    else:
        K.brand_header(status_text="Comparison unavailable", active=False)

    K.portfolio_header(
        "Compare your portfolios.",
        "Explore the differences between statistical and machine-learning strategies.",
        pal["gold"],
        "Side-by-Side Analysis",
        "ok" if state.can_compare() else "warn",
    )

    if run is None or run.get("result") is None:
        if run and run.get("error") is not None:
            K.run_error(run)
        else:
            K.empty_state()
        return

    K.config_strip(run)
    result = run["result"]
    pa, pb = result["portfolio_a"], result["portfolio_b"]

    if result["status"] != "COMPLETE":
        K.notice(
            "error",
            "Portfolio comparison is unavailable.",
            "Both Portfolio A and Portfolio B require a usable solution for comparison.",
        )
        for label, p, k in (("Statistical Portfolio", pa, "portfolio_a"), ("ML Portfolio", pb, "portfolio_b")):
            if p is None or not p.usable:
                reason = (p.error if p is not None else result["errors"].get(k)) or "No usable solution."
                K.notice("warn", f"{label}:", backend.sanitize(str(reason)))
        return

    same_conditions = (
        pa.covariance_sha256 == pb.covariance_sha256
        and pa.risk_aversion == pb.risk_aversion
    )
    if same_conditions:
        K.notice(
            "ok",
            "Identical optimization conditions confirmed.",
            f"Shared 112-asset universe, covariance matrix, constraints, and λ = {pa.risk_aversion:g}.",
        )
    else:
        K.notice(
            "error",
            "Portfolio inputs do not match.",
            "Do not interpret this comparison because covariance or risk aversion differed.",
        )

    H = int(run["horizon"])
    anim_base = state.should_animate(("compare_base", run["key"], run["capital"], id(result)))

    # ---- 1. Main Comparison Cards (Ex-Ante Model-Implied) --------------------
    st.markdown(f"## Expected Characteristics ({H} Trading Days)")
    diff_er = None if pa.expected_return is None or pb.expected_return is None else pb.expected_return - pa.expected_return
    diff_vol = None if pa.volatility is None or pb.volatility is None else pb.volatility - pa.volatility
    diff_var = None if pa.variance is None or pb.variance is None else pb.variance - pa.variance
    diff_n = None if pa.n_selected is None or pb.n_selected is None else pb.n_selected - pa.n_selected

    cmp_cards = "".join([
        _cmp_card_html(
            "Expected Return",
            F.pct(pa.expected_return),
            F.pct(pb.expected_return),
            f"B − A: {F.NA if diff_er is None else f'{diff_er * 100:+.2f} pp'}",
        ),
        _cmp_card_html(
            "Volatility",
            F.pct(pa.volatility),
            F.pct(pb.volatility),
            f"B − A: {F.NA if diff_vol is None else f'{diff_vol * 100:+.2f} pp'}",
        ),
        _cmp_card_html(
            "Variance",
            F.sci(pa.variance),
            F.sci(pb.variance),
            f"B − A: {F.NA if diff_var is None else f'{diff_var:+.3e}'}",
        ),
        _cmp_card_html(
            "Selected Assets",
            str(pa.n_selected),
            str(pb.n_selected),
            f"B − A: {F.NA if diff_n is None else f'{diff_n:+d}'}",
        ),
    ])
    cls_grid = "v-cmp-grid v-reveal" if anim_base else "v-cmp-grid"
    st.markdown(f'<div class="{cls_grid}">{cmp_cards}</div>', unsafe_allow_html=True)

    # ---- 2. Allocation & Holdings Comparison ---------------------------------
    st.markdown("## Allocation & Holdings Comparison")
    sectors = _sector_map()
    ra = allocation_rows(pa, run["capital"], sectors)
    rb = allocation_rows(pb, run["capital"], sectors)
    ov = overlap(ra, rb)

    K.kpi_row(
        [
            ("Shared Assets", str(len(ov["common"])), ", ".join(ov["common"]) or "None", "", "accent-gold"),
            ("Unique to Statistical (A)", str(len(ov["only_a"])), ", ".join(ov["only_a"]) or "None", "", "accent-blue"),
            ("Unique to ML (B)", str(len(ov["only_b"])), ", ".join(ov["only_b"]) or "None", "", "accent-gold"),
        ],
        animate=anim_base,
    )

    wa = {r["ticker"]: r["weight"] for r in ra}
    wb = {r["ticker"]: r["weight"] for r in rb}
    tickers = sorted(set(wa) | set(wb), key=lambda t: -max(wa.get(t, 0.0), wb.get(t, 0.0)))

    st.write("")
    with st.container(border=True):
        st.markdown("**Side-by-Side Asset Weights**")
        charts.render_weights_comparison(wa, wb, tickers, mode=mode, animate=anim_base)

    K.table(
        [
            {
                "t": t,
                "s": sectors.get(t, "n/a"),
                "a": F.pct(wa[t]) if t in wa else "—",
                "b": F.pct(wb[t]) if t in wb else "—",
                "d": f"{(wb.get(t, 0.0) - wa.get(t, 0.0)) * 100:+.2f} pp",
            }
            for t in tickers
        ],
        [
            ("t", "Asset / Ticker"),
            ("s", "Sector"),
            ("a", "Statistical (A)"),
            ("b", "ML (B)"),
            ("d", "Difference (B − A)"),
        ],
        numeric_cols=("a", "b", "d"),
        animate=anim_base,
    )

    # ---- 3. Realized Historical Performance (comparaison.py) -----------------
    st.markdown("## Realized Historical Performance")
    labels = list(C.EVALUATION_WINDOWS)
    label = st.selectbox(
        "Evaluation window",
        labels,
        index=labels.index(C.DEFAULT_WINDOW),
        help="Evaluates fixed target weights up to the final date in the historical dataset.",
    )
    comp, err = _comparison(run, label)
    if err is not None:
        K.run_error({"error": err})
        st.markdown("## Key Investor Insights")
        _render_insights(pa, pb, ov, None, H)
        return

    anim_hist = state.should_animate(("compare_hist", run["key"], label, id(result)))
    d = comp.to_dict()
    md = d["metadata"]

    if not md.get("out_of_sample_verified"):
        K.notice(
            "warn",
            "In-sample historical evaluation.",
            "Both portfolios were constructed using data overlapping this window. "
            "Realized results illustrate historical behavior rather than out-of-sample forecasting skill.",
        )

    st.caption(
        f'{md["observation_count"]:,} daily observations ({md["evaluation_start"]} to '
        f'{md["evaluation_end"]}). {md["rebalancing_method"]}'
    )

    metrics_a = d["portfolio_a"]["metrics"]
    metrics_b = d["portfolio_b"]["metrics"]
    diffs = d["comparison"]["differences"]
    favours = d["comparison"]["favours"]
    reading = d["comparison"]["interpretation"]
    fav_text = {"A": "Statistical (A)", "B": "ML (B)", "tie": "Tie", None: F.NA}

    K.table(
        [
            {
                "m": C.METRIC_LABELS.get(n, n),
                "a": F.metric_value(n, metrics_a[n]),
                "b": F.metric_value(n, metrics_b[n]),
                "d": F.metric_delta(n, diffs.get(n)),
                "f": fav_text.get(favours.get(n), F.NA),
                "r": reading.get(n, ""),
            }
            for n in metrics_a
        ],
        [
            ("m", "Metric"),
            ("a", "Statistical (A)"),
            ("b", "ML (B)"),
            ("d", "A − B"),
            ("f", "Higher / Lower Edge"),
            ("r", "Reading"),
        ],
        numeric_cols=("a", "b", "d"),
        animate=anim_hist,
    )

    for tag, name in (("portfolio_a", "Statistical Portfolio"), ("portfolio_b", "ML Portfolio")):
        for metric, reason in d[tag]["unavailable_metrics"].items():
            K.notice("warn", f"{name}: {C.METRIC_LABELS.get(metric, metric)} unavailable.", reason)

    series_a = d["portfolio_a"].get("series")
    series_b = d["portfolio_b"].get("series")
    if series_a and series_b and series_a.get("dates"):
        n = len(series_a["dates"])
        step = max(1, math.ceil(n / 260))
        w_dates, w_a, w_b = _sampled_series(d, "wealth", float(run["capital"]), step)
        dd_dates, dd_a, dd_b = _sampled_series(d, "drawdown", 1.0, step)
        g_col, d_col = st.columns(2, gap="large")
        with g_col:
            with st.container(border=True):
                st.markdown("**Growth of Investment Capital**")
                charts.render_two_line_chart(w_dates, w_a, w_b, y_kind="money", mode=mode, animate=anim_hist)
        with d_col:
            with st.container(border=True):
                st.markdown("**Historical Drawdown**")
                charts.render_two_line_chart(dd_dates, dd_a, dd_b, y_kind="pct", mode=mode, animate=anim_hist)
        st.caption("Hypothetical daily-rebalanced replay of fixed weights; excludes transaction costs and taxes.")
    else:
        K.notice("info", "Time-series charts unavailable.", "Historical return series were not returned for this window.")

    # ---- 4. Investor Insights ------------------------------------------------
    st.markdown("## Key Investor Insights")
    _render_insights(pa, pb, ov, d, H)

    # ---- 5. Genuine Comparison Warnings & Notes ------------------------------
    for w in md.get("warnings", []):
        K.notice("warn", "Comparison note:", w)
    for note in md.get("data_notes", []):
        K.notice("info", "Dataset note:", note)
