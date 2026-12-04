import streamlit as st

from .. import components as K
from .. import state


def render() -> None:
    st.markdown(
        '<div class="pf-hero"><h1>Two sets of return expectations. One optimizer. A fair comparison.</h1>'
        '<p>Project_Finance builds two portfolios from the same 112-asset universe, covariance matrix, '
        'risk aversion and constraints. Only the expected returns differ: historical statistics for '
        'Portfolio A, machine-learning predictions for Portfolio B.</p></div>',
        unsafe_allow_html=True,
    )

    a, b = st.columns(2)
    with a:
        with st.container(border=True):
            K.identity("Portfolio A", "Statistical expected returns", "#0B1930")
            st.write("Expected returns are the historical mean of daily returns, scaled to your "
                     "horizon. The covariance matrix comes from the same history.")
    with b:
        with st.container(border=True):
            K.identity("Portfolio B", "Machine-learning expected returns", "#C5A45D")
            st.write("Expected returns are predicted by a model trained on price-based features. "
                     "The covariance matrix and every constraint are identical to Portfolio A.")

    st.markdown("## How it works")
    st.markdown(
        '''
<div class="pf-card">
<div class="pf-step"><div class="n">1</div><div class="b"><b>Configure</b><span>Choose an investment horizon, a risk tolerance and your initial capital.</span></div></div>
<div class="pf-step"><div class="n">2</div><div class="b"><b>Estimate</b><span>Statistical estimates and machine-learning predictions are computed for the chosen horizon.</span></div></div>
<div class="pf-step"><div class="n">3</div><div class="b"><b>Optimize</b><span>A cardinality-constrained Markowitz model is solved with CPLEX once per portfolio.</span></div></div>
<div class="pf-step"><div class="n">4</div><div class="b"><b>Compare</b><span>Review each portfolio, then compare them on realized historical performance and risk.</span></div></div>
</div>''',
        unsafe_allow_html=True,
    )
    st.write("")

    run = state.current_run()
    if run and run.get("result") is not None:
        K.notice("ok", "A run is available.",
                 f'Horizon {run["horizon"]} trading days, λ = {run["lam"]:g}. Open the portfolio pages from the menu.')
    c1, c2 = st.columns([1, 3])
    with c1:
        K.page_link("config", "Start with your configuration", ":material/tune:")
    st.caption("Forecasts and historical results are not guarantees of future returns. "
               "The application does not place trades or move money.")
