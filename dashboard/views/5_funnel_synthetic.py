"""Funnel analytics - SYNTHETIC. Quarantined: this page shows generated data."""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_HERE = _Path(__file__).resolve()
for _p in (_HERE.parents[1], _HERE.parents[2]):
    if str(_p) not in _sys.path:
        _sys.path.insert(0, str(_p))


import plotly.express as px
import streamlit as st

import data_access as da
import theme

st.title("Funnel Analytics (Synthetic)")

st.markdown(theme.synthetic_banner(
    "SYNTHETIC DATA. These events were generated, not observed. The source dataset "
    "is transactions only: it contains no product views, no cart events and no "
    "browsing. The purchase is the only real event on this page. Every stage before "
    "it, and every stage conversion rate, is a chosen parameter. Nothing here is "
    "evidence about real customer behaviour, and no figure from this page appears "
    "in any business finding."
), unsafe_allow_html=True)

summ = da.csv("synthetic_funnel_summary")
cat = da.csv("synthetic_funnel_by_category")
drop = da.csv("synthetic_funnel_dropoffs")
rec = da.results()["synthetic_funnel"]

st.header("The method, shown on generated data")
st.markdown(
    "A real funnel analysis would use session-level events from a web or app log. "
    "This page demonstrates the calculation: stage counts, step conversion, and "
    "where the largest number of sessions are lost. It exists so the method can be "
    "checked against a dataset that has the events, not so that these percentages "
    "are read as findings."
)

fig = px.funnel(summ, x="sessions_reaching", y="stage",
                title="SYNTHETIC funnel - generated sessions by furthest stage reached")
fig.update_traces(marker=dict(color=theme.ACCENT))
st.plotly_chart(fig, width="stretch")

st.header("Where sessions are lost")
st.markdown(theme.definition(
    "Steps are ranked by <b>sessions lost</b>, not by percentage. A small percentage "
    "drop at a wide stage loses more customers than a large drop at a narrow one, "
    "and ranking by percentage hides that."
), unsafe_allow_html=True)
st.dataframe(drop.style.format({"step_conversion_pct": "{:.1f}%"}),
             width="stretch", hide_index=True)

st.header("Chosen parameters")
st.markdown(theme.synthetic_banner(
    "These are inputs I chose, loosely resembling common e-commerce norms. They were "
    "not measured from any retailer, and changing them changes every percentage on "
    "this page."
), unsafe_allow_html=True)
st.json(rec["stage_conversion_parameters"])
st.caption(f"Browse multiplier (non-converting sessions per real purchase): "
           f"{rec['browse_multiplier']}. Real component: {rec['real_component']}.")
