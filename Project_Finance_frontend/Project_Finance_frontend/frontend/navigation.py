"""VESTNI persistent four-screen navigation and collapsible sidebar."""
from __future__ import annotations

from typing import Optional, Set

import streamlit as st

from . import state
from .theme import logo_data_uri, stretch
from .views import comparison, home, portfolio

NAV_ITEMS = (
    ("home", "Home", ":material/home:"),
    ("stat", "Statistical Portfolio", ":material/analytics:"),
    ("ml", "ML Portfolio", ":material/auto_graph:"),
    ("compare", "Comparison", ":material/compare_arrows:"),
)


def _stat_portfolio() -> None:
    portfolio.render("portfolio_a")


def _ml_portfolio() -> None:
    portfolio.render("portfolio_b")


def build_pages(unlocked: bool = False, allowed: Optional[Set[str]] = None) -> dict:
    """Register only the pages accessible for the current generation state."""
    if allowed is None:
        allowed = {"home", "stat", "ml", "compare"} if unlocked else {"home"}

    pages = {
        "home": st.Page(
            home.render,
            title="Home",
            icon=":material/home:",
            url_path="home",
            default=True,
        ),
    }
    if "stat" in allowed:
        pages["stat"] = st.Page(
            _stat_portfolio,
            title="Statistical Portfolio",
            icon=":material/analytics:",
            url_path="statistical-portfolio",
        )
    if "ml" in allowed:
        pages["ml"] = st.Page(
            _ml_portfolio,
            title="ML Portfolio",
            icon=":material/auto_graph:",
            url_path="ml-portfolio",
        )
    if "compare" in allowed:
        pages["compare"] = st.Page(
            comparison.render,
            title="Comparison",
            icon=":material/compare_arrows:",
            url_path="comparison",
        )
    return pages


def active_page_key(pages: dict, active_page) -> str:
    """Resolve the active page key from the StreamlitPage returned by st.navigation."""
    for key, page in pages.items():
        if page is active_page or getattr(page, "url_path", None) == getattr(active_page, "url_path", None):
            return key
    return "home"


def render_sidebar(pages: dict, active_key: str) -> None:
    """Render the collapsible persistent sidebar with four primary navigation buttons."""
    pinned = bool(st.session_state.get("sidebar_pinned", False))
    with st.sidebar:
        st.markdown(
            f"""
            <div class="v-sb-brand">
                <img class="v-sb-logo" src="{logo_data_uri()}" alt="VESTNI" />
                <div class="v-sb-brand-text">
                    <div class="v-sb-name">VESTNI</div>
                    <div class="v-sb-tag">Portfolio Intelligence</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="v-sb-section">Navigation</div>', unsafe_allow_html=True)

        for key, label, icon in NAV_ITEMS:
            is_available = key in pages
            is_active = key == active_key
            if st.button(
                label,
                key=f"sb_nav_{key}",
                icon=icon,
                help=label if is_available else f"{label} (available after generating portfolios)",
                type="primary" if is_active else "secondary",
                disabled=not is_available,
                **stretch(st.button),
            ):
                if is_available and not is_active:
                    st.switch_page(pages[key])

        st.markdown('<div class="v-sb-pin-wrap">', unsafe_allow_html=True)
        pin_label = "Auto-collapse rail" if pinned else "Pin sidebar open"
        pin_icon = ":material/left_panel_close:" if pinned else ":material/dock_to_right:"
        if st.button(
            pin_label,
            key="sb_pin_toggle",
            icon=pin_icon,
            type="secondary",
            help="Switch between hover-expanding rail and pinned sidebar",
            **stretch(st.button),
        ):
            state.toggle_sidebar_pin()
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
