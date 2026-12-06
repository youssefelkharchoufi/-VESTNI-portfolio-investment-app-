"""VESTNI — Portfolio Intelligence | Streamlit entry point.

Run:
    python -m streamlit run streamlit_app.py
"""
import logging

import streamlit as st

from frontend import components as K, state, theme

_icon = str(theme.LOGO_PATH) if theme.LOGO_PATH.exists() else "◆"
st.set_page_config(
    page_title="VESTNI — Portfolio Intelligence",
    page_icon=_icon,
    layout="wide",
    initial_sidebar_state="expanded",
)

from frontend.navigation import active_page_key, build_pages, render_sidebar  # noqa: E402

logging.basicConfig(level=logging.INFO)

state.init()
theme.inject(
    mode=state.theme_mode(),
    sidebar_pinned=bool(st.session_state.get("sidebar_pinned", False)),
)
K.render_intro_splash()

allowed = state.accessible_keys()
pages = build_pages(allowed=allowed)
st.session_state["pages"] = pages

active_page = st.navigation(list(pages.values()), position="hidden")

target = st.session_state.pop("navigate_to", None)
if target and target in pages:
    st.switch_page(pages[target])

render_sidebar(pages, active_page_key(pages, active_page))
active_page.run()
