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


def _execute(req: dict) -> None:
    """Run the backend for one request and store the outcome in session state."""
    ss = st.session_state
    key = (req["horizon"], req["lam"])
    record = {"horizon": req["horizon"], "risk": req["risk"], "lam": req["lam"],
              "capital": req["capital"], "result": None, "error": None, "key": key}

    with st.status("Running portfolio optimization", expanded=True) as status:
        if key in ss["run_cache"]:
            st.write("Reusing the optimization already computed for this horizon and risk level.")
            record["result"] = ss["run_cache"][key]
        else:
            bar = st.progress(0.0, text="Starting")

            def progress(fraction: float, message: str) -> None:
                bar.progress(min(max(fraction, 0.0), 1.0), text=message)

            try:
                record["result"] = backend.run_pipeline(req["horizon"], req["lam"], progress)
            except Exception as exc:  # noqa: BLE001 - translated for the user
                record["error"] = backend.explain_exception(exc)

        if record["error"] is not None:
            status.update(label="The run could not be completed", state="error", expanded=True)
        else:
            result = record["result"]
            if result["status"] == "COMPLETE":
                state.cache_run(key, result)
                status.update(label="Both portfolios optimized", state="complete", expanded=False)
            else:
                status.update(label="Run finished with problems", state="error", expanded=True)

    ss["run"] = record


def render() -> None:
    ss = st.session_state
    st.title("Investment Configuration")
    st.markdown('<p class="pf-lead">These three inputs apply to both portfolios, so the comparison stays fair.</p>',
                unsafe_allow_html=True)

    horizons = _horizons()
    options = horizons["validated"]
    if horizons.get("source") == "fallback":
        K.notice("warn", "Horizon list is from documentation.",
                 "The machine-learning module could not report its supported horizons, so Team 4's "
                 "documented grid is shown. A horizon the module rejects will produce an error message.")
    if ss["draft_horizon"] not in options:
        ss["draft_horizon"] = C.DEFAULT_HORIZON if C.DEFAULT_HORIZON in options else options[0]

    busy = bool(ss["running"])
    if busy and ss["run_requested"] is None:
        ss["running"] = False
        busy = False

    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Investment horizon")
            st.selectbox(
                "Trading days", options,
                index=options.index(ss["draft_horizon"]), key="w_horizon", disabled=busy,
                format_func=lambda h: f"{h} trading days (about {h / 21:.1f} months)",
                on_change=_set, args=("draft_horizon", "w_horizon"),
                help=f"Supported range: {horizons['min']}–{horizons['max']} trading days. "
                     "Returns and covariance are measured over this horizon, not annualized.")

        with st.container(border=True):
            st.subheader("Risk tolerance")
            st.radio(
                "Risk tolerance", C.RISK_ORDER, index=C.RISK_ORDER.index(ss["draft_risk"]),
                key="w_risk", horizontal=True, disabled=busy, label_visibility="collapsed",
                format_func=lambda k: C.RISK_PROFILES[k]["label"],
                on_change=_set, args=("draft_risk", "w_risk"))
            prof = C.RISK_PROFILES[ss["draft_risk"]]
            st.write(f'{prof["summary"]} Risk-aversion λ = **{prof["lambda"]:g}**.')
            with st.expander("How risk tolerance maps to λ"):
                st.markdown(
                    "The model maximizes **expected return − λ × variance**. A higher λ penalizes variance "
                    "more, so lower risk tolerance means a higher λ.\n\n"
                    + "\n".join(f'- {C.RISK_PROFILES[k]["label"]}: λ = {C.RISK_PROFILES[k]["lambda"]:g}'
                                for k in C.RISK_ORDER)
                    + "\n\nExpected returns and covariance both grow roughly in proportion to the "
                      "horizon, so the same λ gives a comparable trade-off at every horizon. "
                      "Values were calibrated on the project's own estimates: λ = 1 is the existing "
                      "integration default and yields a concentrated, return-seeking portfolio; "
                      "λ = 5 sits mid-way on the risk–return frontier; λ = 20 is close to the "
                      "minimum-variance portfolio, and larger values change little.")

        with st.container(border=True):
            st.subheader("Initial capital")
            st.number_input(
                f"Amount ({C.CURRENCY_CODE})", min_value=0.0, step=1000.0, format="%.2f",
                value=float(ss["draft_capital"]), key="w_capital", disabled=busy,
                on_change=_set, args=("draft_capital", "w_capital"),
                help="Used only to convert portfolio weights into dollar amounts.")
            st.caption(f"Amounts are in US dollars ({C.CURRENCY_CODE}). This application does not "
                       "execute trades or transfer money.")

    d = state.draft()
    errors = F.validate_configuration(d["horizon"], d["risk"], d["capital"], options)
    lam = state.lam_for(d["risk"]) if d["risk"] in C.RISK_PROFILES else None

    with right:
        st.subheader("Summary")
        K.kpi("Investment horizon", f'{d["horizon"]} trading days', tone="navy")
        st.write("")
        K.kpi("Risk profile", C.RISK_PROFILES[d["risk"]]["label"], tone="navy")
        st.write("")
        K.kpi("Risk aversion λ", f"{lam:g}" if lam is not None else "n/a", "Same for both portfolios", tone="navy")
        st.write("")
        K.kpi("Initial capital", F.money(d["capital"]) if not F.validate_capital(d["capital"]) else "n/a",
              C.CURRENCY_CODE, tone="navy")

    for message in errors:
        K.notice("error", message)

    clicked = st.button("Run portfolio optimization", type="primary",
                        disabled=busy or bool(errors), **stretch(st.button))
    if clicked:
        ss["run_requested"] = {"horizon": d["horizon"], "risk": d["risk"], "lam": lam, "capital": float(d["capital"])}
        ss["running"] = True
        st.rerun()

    if ss["running"] and ss["run_requested"] is not None:
        req = ss["run_requested"]
        try:
            _execute(req)
        finally:
            ss["running"] = False
            ss["run_requested"] = None
        st.rerun()

    run = state.current_run()
    if run:
        st.divider()
        if run["error"] is not None:
            K.run_error(run)
        else:
            result = run["result"]
            if result["status"] == "COMPLETE":
                K.notice("ok", "Both portfolios were optimized.", "Open the results from the links below.")
            elif result["status"] == "PARTIAL":
                K.notice("warn", "Only one portfolio could be optimized.",
                         "The comparison is unavailable. Open the portfolio pages for details.")
            else:
                K.notice("error", "Neither portfolio produced a usable solution.",
                         "Open the portfolio pages for the solver messages.")
            c1, c2, c3 = st.columns(3)
            with c1:
                K.page_link("a", "Portfolio A", ":material/analytics:")
            with c2:
                K.page_link("b", "Portfolio B", ":material/model_training:")
            with c3:
                K.page_link("compare", "Comparison", ":material/compare_arrows:")
            if state.stale_fields():
                K.notice("warn", "Your inputs changed since the last run.",
                         "Run the optimization again to apply them.")
