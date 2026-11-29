"""First purchase and repeat behaviour, with right-censoring handled explicitly."""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_HERE = _Path(__file__).resolve()
for _p in (_HERE.parents[1], _HERE.parents[2]):
    if str(_p) not in _sys.path:
        _sys.path.insert(0, str(_p))


import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import data_access as da
import theme

st.title("First Purchase and Repeat Behaviour")

r = da.results()
rb = r["repeat_behaviour"]
km = da.csv("km_curve_category")
rr = da.csv("repeat_rates_category")
cr = da.csv("category_repeat")

st.markdown(theme.definition(
    "<b>Why this page needs care.</b> The file ends on 1 January 2018. A household "
    "that first buys a category in week 50 has about two weeks left to repeat; one "
    "that first buys in week 20 has about eight months. Counting both in a "
    "'repeat within 90 days' rate guarantees a false negative for the late buyers. "
    "Two corrections are shown: a <b>restricted rate</b> that only counts households "
    "with the full window available, and a <b>Kaplan-Meier</b> curve that uses "
    "partial follow-up instead of discarding it."
), unsafe_allow_html=True)

lc = rb["category_level"]
c = st.columns(4)
c[0].metric("Category adoption events", f"{lc['adopters']:,}")
c[1].metric("Median days observed", f"{lc['median_days_observed']:.0f}")
c[2].metric("Excluded from 90-day window", f"{lc['pct_excluded_90d']:.1f}%")
c[3].metric("Kaplan-Meier repeat by 90 days", f"{lc['km_repeat_by_90d_pct']:.1f}%")

st.header("Restricted versus naive repeat")
st.markdown(theme.caveat(
    f"The naive 90-day rate counts every adopter as a potential repeater. Correcting "
    f"for censoring raises the median category's 90-day repeat rate by "
    f"<b>{rb['censoring_bias_90d_pp']:.1f} percentage points</b>. That is the bias a "
    "naive dashboard would carry silently."
), unsafe_allow_html=True)

show = rr.sort_values("adopters", ascending=False).head(25)
long = show.melt(id_vars="product_category",
                 value_vars=["repeat_90d_pct", "repeat_90d_naive_pct"],
                 var_name="method", value_name="pct")
long["method"] = long.method.map({"repeat_90d_pct": "Restricted (correct)",
                                  "repeat_90d_naive_pct": "Naive (biased low)"})
fig = px.bar(long, x="pct", y="product_category", color="method", barmode="group",
             orientation="h", labels={"pct": "Repeat within 90 days (%)", "product_category": ""},
             title="90-day repeat: restricted against naive, 25 largest categories by adopters")
fig.update_layout(height=900)
st.plotly_chart(fig, width="stretch")

st.header("Repeat curve over time")
kc = km[km.day <= 180]
fig2 = go.Figure()
fig2.add_trace(go.Scatter(x=kc.day, y=100 * kc.cum_repeat_prob, mode="lines",
                          line=dict(color=theme.ACCENT, width=2.5),
                          name="Category repeat (Kaplan-Meier)"))
for d in (30, 60, 90):
    fig2.add_vline(x=d, line=dict(color=theme.GRID, dash="dot"))
fig2.update_layout(xaxis_title="Days after first purchase",
                   yaxis_title="Cumulative probability of repeat (%)",
                   title="Kaplan-Meier repeat curve, all category adoptions")
st.plotly_chart(fig2, width="stretch")
st.markdown(
    f"By 30 days roughly **{lc['km_repeat_by_30d_pct']:.0f}%** of new category buyers "
    f"have bought again, rising to **{lc['km_repeat_by_90d_pct']:.0f}%** by 90 days. "
    "The curve is still climbing at 180 days, so most of the eventual repeat "
    "happens after the window a campaign would usually measure. Short-window "
    "experiments will undercount stickiness."
)

st.header("Brand-level repeat")
bl = rb["brand_level"]
st.markdown(
    f"At brand level the Kaplan-Meier figures are lower: **{bl['km_repeat_by_30d_pct']:.1f}%** "
    f"by 30 days, **{bl['km_repeat_by_90d_pct']:.1f}%** by 90 days. A brand is a "
    "narrower behaviour than a category, so fewer adopters return to the same brand. "
    "This is the number a new-to-brand incentive has to lift."
)

st.header("Post-adoption repeat in the experiment-relevant window")
st.markdown(theme.definition(
    "This is the table the category-level opportunity score uses. The repeat rate is the "
    "<b>90-day restricted rate</b>: repeaters on a later day within 90 days, divided by "
    "adopters observed for at least 90 days after their first purchase. The naive any-time "
    "rate is shown beside it to make the censoring bias visible."
), unsafe_allow_html=True)
st.dataframe(
    cr.head(20)[["product_category", "adopters", "at_risk", "repeated", "repeat_rate_pct",
                 "repeat_rate_naive_pct",
                 "median_days_observed_after_first", "spend_per_adopter"]].style.format({
        "repeat_rate_pct": "{:.1f}%", "repeat_rate_naive_pct": "{:.1f}%", "spend_per_adopter": "${:,.2f}",
        "median_days_observed_after_first": "{:.0f}"}),
    width="stretch", hide_index=True)
