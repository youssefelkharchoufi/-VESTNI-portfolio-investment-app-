import streamlit as st

from .. import backend
from .. import config as C


def render() -> None:
    st.title("Methodology")
    st.markdown('<p class="pf-lead">How the two portfolios are built, and what the results can and cannot tell you.</p>',
                unsafe_allow_html=True)

    settings = backend.model_settings()
    if settings:
        limits = (f'between {settings["min_assets"]} and {settings["max_assets"]} assets, each holding '
                  f'{settings["lower_bound"]:.0%} to {settings["upper_bound"]:.0%} of capital')
    else:
        limits = "within the cardinality and weight limits defined in model.py"

    with st.container(border=True):
        st.subheader("Statistical estimates (Team 3)")
        st.write("Expected returns are the historical mean of daily returns multiplied by the horizon length. "
                 "The covariance matrix is the sample covariance of daily returns, also scaled to the horizon. "
                 "Both therefore describe the same period.")
    with st.container(border=True):
        st.subheader("Machine-learning predictions (Team 4)")
        st.write("A model trained on price-based features (returns, volatility, moving-average ratios) predicts "
                 "the return of each asset over the chosen horizon. The model is validated on a fixed grid of "
                 "horizons, so only those horizons are offered. Its predictions are as of the last date in the "
                 "dataset, which may be well in the past.")
    with st.container(border=True):
        st.subheader("Portfolio optimization (Team 5)")
        st.write(f"A cardinality-constrained Markowitz model, solved with IBM CPLEX, chooses {limits}. "
                 "It maximizes expected return minus λ times variance, with long-only weights that sum to 100%.")
        st.latex(r"\max_{w,z}\; w^\top \mu - \lambda\, w^\top \Sigma\, w")
    with st.container(border=True):
        st.subheader("Portfolio A versus Portfolio B")
        st.write("The two optimizations are identical except for μ: Portfolio A uses the statistical vector, "
                 "Portfolio B the machine-learning vector. Using one Σ, one λ and one set of constraints means any "
                 "difference in holdings comes from the return expectations alone.")
    with st.container(border=True):
        st.subheader("The risk-aversion parameter λ")
        st.write("λ sets how heavily variance is penalized. A higher λ favours steadier portfolios, so low risk "
                 "tolerance maps to a high λ. This application uses "
                 + ", ".join(f'λ = {v["lambda"]:g} for {k.lower()} tolerance' for k, v in C.RISK_PROFILES.items())
                 + ". Because μ and Σ both grow with the horizon, the same λ gives a comparable trade-off at every horizon.")
    with st.container(border=True):
        st.subheader("Limitations")
        st.markdown(
            "- Prediction and estimation use history that includes the evaluation window, so comparisons of "
            "realized performance are in-sample.\n"
            "- The dataset's last date can be months old; nothing here is a live market forecast.\n"
            "- The universe is current large caps (survivorship bias) and contains two synthetic assets, SYN1 and SYN2.\n"
            "- The machine-learning signal may be weak; Team 4's own warnings are shown on the Portfolio B page.\n"
            "- Weight bounds and cardinality limits are provisional project settings.\n"
            "- Nothing here is investment advice, and the application never executes trades.")
