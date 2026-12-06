"""Screen 1 — VESTNI Home & Investment Configuration."""
from __future__ import annotations

import streamlit as st

from .. import backend, state
from .. import components as K
from .. import config as C
from .. import formatting as F
from ..theme import stretch


@st.cache_data(show_spinner=False)
def _horizons() -> dict:
    return backend.get_supported_horizons()


def _set(draft_key: str, widget_key: str) -> None:
    st.session_state[draft_key] = st.session_state[widget_key]


def _apply_capital_preset(amount: float) -> None:
    st.session_state["draft_capital"] = float(amount)
    st.session_state["w_capital"] = float(amount)


def _execute(req: dict) -> None:
    """Run the backend pipeline for one request and update session state."""
    ss = st.session_state
    key = (req["horizon"], req["lam"])
    record = {
        "horizon": req["horizon"],
        "risk": req["risk"],
        "lam": req["lam"],
        "capital": req["capital"],
        "result": None,
        "error": None,
        "key": key,
    }

    with st.status("Generating your portfolios", expanded=True) as status:
        if key in ss["run_cache"]:
            st.write("Reusing validated portfolio optimization for this horizon and risk profile.")
            record["result"] = ss["run_cache"][key]
        else:
            bar = st.progress(0.0, text="Initializing portfolio engine")

            def progress(fraction: float, message: str) -> None:
                bar.progress(min(max(fraction, 0.0), 1.0), text=message)

            try:
                record["result"] = backend.run_pipeline(
                    req["horizon"],
                    req["lam"],
                    progress,
                )
            except Exception as exc:  # noqa: BLE001 - translated for the investor
                record["error"] = backend.explain_exception(exc)

        if record["error"] is not None:
            status.update(label="Portfolio generation could not be completed", state="error", expanded=True)
        else:
            result = record["result"]
            if result["status"] == "COMPLETE":
                state.cache_run(key, result)
                status.update(label="Portfolios generated", state="complete", expanded=False)
            elif result["status"] == "PARTIAL":
                status.update(label="Generation completed with partial results", state="error", expanded=True)
            else:
                status.update(label="Optimization did not produce a usable portfolio", state="error", expanded=True)

    ss["run"] = record


def render() -> None:
    ss = st.session_state

    active_run = state.current_run()
    if state.has_results() and active_run is not None:
        pill = (
            f'{active_run["horizon"]}d · {active_run["risk"]} Risk · '
            f'{F.money(active_run["capital"])} {C.CURRENCY_CODE}'
        )
        K.brand_header(status_text=pill, active=True)
    else:
        K.brand_header(status_text="Profile configuration", active=False)

    st.markdown(
        """
        <div class="v-hero v-reveal">
            <div class="v-eyebrow">Portfolio Intelligence</div>
            <h1>Invest with intelligence.</h1>
            <p>Discover optimized portfolios built around your investment horizon and risk preferences.</p>
            <div class="v-hero-meta">
                <span class="v-chip">Statistical Strategy (Portfolio A)</span>
                <span class="v-chip">Machine-Learning Strategy (Portfolio B)</span>
                <span class="v-chip">Unified Risk &amp; Allocation Framework</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    horizons = _horizons()
    options = horizons["validated"]
    if ss["draft_horizon"] not in options:
        ss["draft_horizon"] = C.DEFAULT_HORIZON if C.DEFAULT_HORIZON in options else options[0]

    busy = bool(ss["running"])
    if busy and ss["run_requested"] is None:
        ss["running"] = False
        busy = False

    left, right = st.columns([1.45, 1.0], gap="large")

    with left:
        if horizons.get("source") == "fallback":
            K.notice(
                "warn",
                "Using documented horizon schedule.",
                "Live horizon discovery was unavailable; validated grid options are shown.",
            )

        with st.container(border=True):
            st.markdown("### 1. Investment Horizon")
            st.caption(
                f"Select your target holding period ({horizons['min']}–{horizons['max']} trading days). "
                "Expected returns and portfolio risk are measured over this exact period."
            )
            st.selectbox(
                "Trading horizon",
                options,
                index=options.index(ss["draft_horizon"]),
                key="w_horizon",
                disabled=busy,
                label_visibility="collapsed",
                format_func=lambda h: f"{h} trading days  (~{h / 21:.1f} months)",
                on_change=_set,
                args=("draft_horizon", "w_horizon"),
            )

        with st.container(border=True):
            st.markdown("### 2. Risk Tolerance")
            st.caption("Sets how strongly the optimizer penalizes portfolio variance across both strategies.")
            st.radio(
                "Risk tolerance",
                C.RISK_ORDER,
                index=C.RISK_ORDER.index(ss["draft_risk"]),
                key="w_risk",
                horizontal=True,
                disabled=busy,
                label_visibility="collapsed",
                format_func=lambda k: f'{C.RISK_PROFILES[k]["label"]} (λ = {C.RISK_PROFILES[k]["lambda"]:g})',
                on_change=_set,
                args=("draft_risk", "w_risk"),
            )
            prof = C.RISK_PROFILES[ss["draft_risk"]]
            st.caption(f'{prof["title"]}: {prof["summary"]}')

        with st.container(border=True):
            st.markdown("### 3. Investment Capital (USD)")
            st.caption(
                "Used to translate optimal portfolio weights into dollar allocations. "
                "VESTNI is an analytics platform and does not execute trades."
            )
            st.number_input(
                f"Capital ({C.CURRENCY_CODE})",
                min_value=0.0,
                step=5000.0,
                format="%.2f",
                value=float(ss["draft_capital"]),
                key="w_capital",
                disabled=busy,
                label_visibility="collapsed",
                on_change=_set,
                args=("draft_capital", "w_capital"),
            )
            preset_cols = st.columns(len(C.CAPITAL_PRESETS))
            for col, amt in zip(preset_cols, C.CAPITAL_PRESETS):
                with col:
                    label = f"${int(amt // 1000)}k" if amt < 1_000_000 else "$1M"
                    st.button(
                        label,
                        key=f"cap_preset_{int(amt)}",
                        disabled=busy,
                        on_click=_apply_capital_preset,
                        args=(amt,),
                        **stretch(st.button),
                    )

    d = state.draft()
    errors = F.validate_configuration(d["horizon"], d["risk"], d["capital"], options)
    lam = state.lam_for(d["risk"]) if d["risk"] in C.RISK_PROFILES else None
    cap_display = F.money(d["capital"]) if not F.validate_capital(d["capital"]) else "Enter valid amount"
    risk_display = (
        f'{C.RISK_PROFILES[d["risk"]]["label"]} (λ = {lam:g})'
        if lam is not None
        else "n/a"
    )

    with right:
        st.markdown(
            f"""
            <div class="v-summary-panel">
                <div class="v-summary-title">Profile Summary</div>
                <div class="v-summary-row">
                    <span class="k">Investment Horizon</span>
                    <span class="v">{d["horizon"]} trading days</span>
                </div>
                <div class="v-summary-row">
                    <span class="k">Risk Tolerance</span>
                    <span class="v gold">{risk_display}</span>
                </div>
                <div class="v-summary-row">
                    <span class="k">Investment Capital</span>
                    <span class="v">{cap_display} {C.CURRENCY_CODE}</span>
                </div>
                <div class="v-summary-row">
                    <span class="k">Portfolios Generated</span>
                    <span class="v">Statistical (A) &amp; ML (B)</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        for message in errors:
            K.notice("error", message)

        clicked = st.button(
            "Generate My Portfolios",
            type="primary",
            disabled=busy or bool(errors),
            **stretch(st.button),
        )
        if clicked:
            ss["run_requested"] = {
                "horizon": d["horizon"],
                "risk": d["risk"],
                "lam": lam,
                "capital": float(d["capital"]),
            }
            ss["running"] = True
            st.rerun()

        if ss["running"] and ss["run_requested"] is not None:
            req = ss["run_requested"]
            try:
                _execute(req)
            finally:
                ss["running"] = False
                ss["run_requested"] = None

            latest = ss.get("run")
            if latest and latest.get("error") is None and latest.get("result"):
                if state.has_portfolio("portfolio_a"):
                    ss["navigate_to"] = "stat"
                elif state.has_portfolio("portfolio_b"):
                    ss["navigate_to"] = "ml"
            st.rerun()

        run = state.current_run()
        if run:
            if run["error"] is not None:
                K.run_error(run)
            else:
                result = run["result"]
                if result["status"] == "COMPLETE":
                    K.notice(
                        "ok",
                        "Portfolios ready.",
                        f'Generated for {run["horizon"]} trading days · {run["risk"]} risk · '
                        f'{F.money(run["capital"])}.',
                    )
                elif result["status"] == "PARTIAL":
                    K.notice(
                        "warn",
                        "Partial optimization result.",
                        "One portfolio succeeded and the other could not be optimized.",
                    )
                else:
                    K.notice(
                        "error",
                        "No usable portfolios produced.",
                        "The optimizer did not return a validated solution for this configuration.",
                    )

                available_links = [
                    (k, lbl, ic)
                    for k, lbl, ic in (
                        ("stat", "Statistical", ":material/analytics:"),
                        ("ml", "ML Portfolio", ":material/auto_graph:"),
                        ("compare", "Comparison", ":material/compare_arrows:"),
                    )
                    if k in st.session_state.get("pages", {})
                ]
                if available_links:
                    nav_cols = st.columns(len(available_links))
                    for col, (k, lbl, ic) in zip(nav_cols, available_links):
                        with col:
                            K.page_link(k, lbl, ic)

                if state.stale_fields():
                    K.notice(
                        "warn",
                        "Inputs updated.",
                        "Click 'Generate My Portfolios' to apply your new configuration.",
                    )
        else:
            st.caption(
                "Both portfolios are built from the same 112-asset universe, covariance estimate, "
                "and constraints. Only expected-return inputs differ."
            )
