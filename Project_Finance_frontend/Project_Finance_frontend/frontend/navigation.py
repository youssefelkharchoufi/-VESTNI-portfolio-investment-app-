import streamlit as st

from .views import comparison, configuration, home, methodology, portfolio


def _a():
    portfolio.render("portfolio_a")


def _b():
    portfolio.render("portfolio_b")


def build_pages() -> dict:
    return {
        "home": st.Page(home.render, title="Overview", icon=":material/home:", url_path="overview", default=True),
        "config": st.Page(configuration.render, title="Investment Configuration", icon=":material/tune:", url_path="configuration"),
        "a": st.Page(_a, title="Portfolio A — Statistical", icon=":material/analytics:", url_path="portfolio-a"),
        "b": st.Page(_b, title="Portfolio B — ML", icon=":material/model_training:", url_path="portfolio-b"),
        "compare": st.Page(comparison.render, title="Portfolio Comparison", icon=":material/compare_arrows:", url_path="comparison"),
        "method": st.Page(methodology.render, title="Methodology", icon=":material/menu_book:", url_path="methodology"),
    }
