"""
Category & Brand Adoption Growth Experimentation Lab.

Run from the project root:

    streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

import theme  # noqa: E402

st.set_page_config(
    page_title="Category & Brand Adoption Lab",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(theme.CSS, unsafe_allow_html=True)

pages = [
    st.Page("views/0_category_overview.py", title="Category Adoption Overview", default=True),
    st.Page("views/1_brand_penetration.py", title="Brand Penetration"),
    st.Page("views/2_first_and_repeat.py", title="First Purchase and Repeat"),
    st.Page("views/3_basket.py", title="Cross-Selling and Basket"),
    st.Page("views/4_experiment_planner.py", title="Experiment Planner"),
    st.Page("views/5_funnel_synthetic.py", title="Funnel (Synthetic)"),
]

with st.sidebar:
    st.markdown("### Category & Brand Adoption Lab")
    st.caption("dunnhumby Complete Journey · Jan 2017 – Jan 2018")

st.navigation(pages).run()

with st.sidebar:
    st.markdown("---")
    st.caption(
        "Every figure is computed from the dataset by the tested pipeline, with "
        "two labelled exceptions: experiment sizing is arithmetic on measured "
        "baselines, and the Funnel page is generated synthetic data."
    )
