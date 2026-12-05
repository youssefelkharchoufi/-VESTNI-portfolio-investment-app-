"""VESTNI — Portfolio Intelligence | Streamlit entry point.

Run:
    python -m streamlit run streamlit_app.py
"""
import logging

import streamlit as st

from frontend import state, theme

_icon = str(theme.LOGO_PATH) if theme.LOGO_PATH.exists() else "◆"
st.set_page_config(
    page_title="VESTNI — Portfolio Intelligence",
    page_icon=_icon,
    layout="wide",
    initial_sidebar_state="expanded",
)

from frontend.navigation import active_page_key, build_pages, render_sidebar  # noqa: E402

logging.basicConfig(level=logging.INFO)

theme.inject()
state.init()

allowed = state.accessible_keys()
pages = build_pages(allowed=allowed)
st.session_state["pages"] = pages

active_page = st.navigation(list(pages.values()), position="hidden")

target = st.session_state.pop("navigate_to", None)
if target and target in pages:
    st.switch_page(pages[target])

render_sidebar(pages, active_page_key(pages, active_page))
active_page.run()
