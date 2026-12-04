"""Project_Finance — Streamlit entry point.   Run:  streamlit run streamlit_app.py"""
import logging

import streamlit as st

st.set_page_config(page_title="Project_Finance", page_icon="◆", layout="wide",
                   initial_sidebar_state="expanded")

from frontend import state, theme  # noqa: E402
from frontend.navigation import build_pages  # noqa: E402

logging.basicConfig(level=logging.INFO)

theme.inject()
state.init()

pages = build_pages()
st.session_state["pages"] = pages

with st.sidebar:
    st.markdown('<div class="pf-brand">Project_Finance<small>Portfolio optimization</small></div>',
                unsafe_allow_html=True)

st.navigation(list(pages.values())).run()
