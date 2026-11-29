"""Cross-selling and basket analysis."""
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

st.title("Cross-Selling and Basket Analysis")

r = da.results()
mb = r["market_basket"]
prof = r["basket_profile"]
rules = da.csv("category_rules")
asym = da.csv("rule_asymmetry")
xs = da.csv("cross_sell_candidates")

st.markdown(theme.caveat(
    "<b>Association is not causation.</b> A rule says two categories share baskets "
    "more often than chance. It does not say that showing one causes the other to be "
    "bought. Shared occasion (a barbecue), shared shopper, and existing shelf "
    "adjacency all produce high lift with no complementarity. Every rule on this "
    "page is a <i>hypothesis to test</i>; the experiment planner specifies the test."
), unsafe_allow_html=True)

c = st.columns(4)
c[0].metric("Baskets", f"{prof['baskets']:,}")
c[1].metric("Single-category baskets", f"{prof['single_category_pct']:.1f}%")
c[2].metric("Mean categories per basket", f"{prof['mean_categories_per_basket']:.2f}")
c[3].metric("Rules passing thresholds", f"{mb['rules_found']:,}")

st.markdown(
    f"Most baskets hold a single category: **{prof['single_category_pct']:.1f}%** of "
    "baskets. Basket-building therefore has a narrow starting point in this data, and "
    "any cross-category incentive is working against a shopping pattern that is mostly "
    "one category per trip."
)

st.header("Rules: support, confidence and lift")
st.markdown(theme.definition(
    "<b>Support</b> = share of all baskets containing both categories. "
    "<b>Confidence</b> = of baskets containing A, the share that also contain B. "
    "<b>Lift</b> = confidence ÷ the base rate of B; 1.0 means no association. "
    "Confidence is asymmetric, which matters: it says which direction a recommendation "
    "should point."
), unsafe_allow_html=True)

top = rules.head(20).copy()
top["rule"] = top.antecedent.str.slice(0, 22) + " → " + top.consequent.str.slice(0, 22)
fig = px.bar(top.sort_values("lift"), x="lift", y="rule", orientation="h",
             hover_data=["support", "confidence", "pair_baskets"],
             labels={"lift": "Lift", "rule": ""},
             title="Top 20 category rules by lift (minimum 200 shared baskets)")
fig.update_traces(marker_color=theme.ACCENT)
fig.update_layout(height=560)
st.plotly_chart(fig, width="stretch")

st.header("Direction matters: asymmetric pairs")
st.markdown(theme.definition(
    "Where a pair is strong in one direction and weak in the other, the strong "
    "direction is the actionable one: recommend the consequent to the antecedent's "
    "buyers, not the reverse."
), unsafe_allow_html=True)
st.dataframe(
    asym.head(15)[["strong_direction", "strong_confidence", "weak_direction",
                   "weak_confidence", "confidence_gap", "lift"]].style.format({
        "strong_confidence": "{:.1%}", "weak_confidence": "{:.1%}",
        "confidence_gap": "{:.1%}", "lift": "{:.2f}"}),
    width="stretch", hide_index=True)

st.header("Cross-sell candidates weighted by headroom")
st.markdown(theme.caveat(
    "A high-lift rule pointing at a category every household already buys is "
    "interesting and worthless. The priority score multiplies lift and confidence by "
    "the number of households that have not yet adopted the consequent category. It "
    "ranks where a recommendation has room to work. It is a ranking, not a forecast."
), unsafe_allow_html=True)
st.dataframe(
    xs.head(15)[["antecedent", "consequent", "pair_baskets", "confidence",
                 "lift", "headroom_households", "priority_score"]].style.format({
        "confidence": "{:.1%}", "lift": "{:.2f}", "priority_score": "{:,.0f}",
        "headroom_households": "{:,.0f}"}),
    width="stretch", hide_index=True)
