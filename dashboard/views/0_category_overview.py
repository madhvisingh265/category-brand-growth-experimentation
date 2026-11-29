"""Category Adoption Overview."""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_HERE = _Path(__file__).resolve()
for _p in (_HERE.parents[1], _HERE.parents[2]):
    if str(_p) not in _sys.path:
        _sys.path.insert(0, str(_p))


import pandas as pd
import plotly.express as px
import streamlit as st

import data_access as da
import theme

st.title("Category Adoption Overview")

r = da.results()
dq = da.dq()
pen = da.csv("category_penetration")
adopt = da.csv("category_adoption")
opp = da.csv("category_opportunity")

st.markdown(theme.definition(da.DATASET_NOTE), unsafe_allow_html=True)

c = st.columns(5)
c[0].metric("Households", f"{r['headline']['households']:,}")
c[1].metric("Categories", f"{r['headline']['categories']:,}")
c[2].metric("Baskets", f"{r['headline']['baskets']:,}")
c[3].metric("Analysed spend", theme.usd(r["headline"]["analysis_spend"]))
c[4].metric("Adoption base", f"{r['headline']['adoption_base_households']:,}")

st.markdown(theme.caveat(
    f"<b>What was excluded, and why it matters.</b> Fuel and till-adjustment lines "
    f"are only {dq['pct_rows_excluded']}% of rows but "
    f"{dq['pct_spend_excluded']}% of spend. Fuel is dispensed rather than "
    f"basket-shopped and its <code>quantity</code> is a fractional volume measure "
    f"(up to {dq['exclusions']['fuel_department']['max_quantity_observed']:,} "
    f"against a basket median of 1), so leaving it in destroys every unit metric."
), unsafe_allow_html=True)

# ---------------------------------------------------------------- penetration
st.header("Penetration: who buys what")
st.markdown(theme.definition(
    "<b>Penetration</b> = unique buying households ÷ <b>all</b> households in the "
    "analysis universe. Quoting penetration without naming its denominator is the "
    "most common way this metric misleads."
), unsafe_allow_html=True)

n_show = st.slider("Categories shown", 10, 40, 20, 5)
top = pen.head(n_show).sort_values("penetration_pct")

fig = px.bar(top, x="penetration_pct", y="product_category", orientation="h",
             labels={"penetration_pct": "Penetration (%)", "product_category": ""},
             title=f"Penetration of the {n_show} largest categories by spend")
fig.update_traces(marker_color=theme.ACCENT)
fig.update_layout(height=26 * n_show + 120)
st.plotly_chart(fig, width="stretch")

k = st.columns(3)
k[0].metric("Median penetration", f"{r['category_penetration']['median_penetration_pct']}%")
k[1].metric("Categories above 80%", r["category_penetration"]["categories_above_80pct"])
k[2].metric("Categories below 20%", r["category_penetration"]["categories_below_20pct"])

st.markdown(
    f"Only **{r['category_penetration']['categories_above_80pct']}** of "
    f"{r['headline']['categories']} categories reach 80% penetration, while "
    f"**{r['category_penetration']['categories_below_20pct']}** sit below 20%. "
    "The store's revenue rests on a narrow set of universal categories; almost "
    "everything else is a minority habit, which is where adoption headroom lives."
)

# ---------------------------------------------------------------- spend vs penetration
st.header("Where the headroom is")
st.markdown(theme.definition(
    "Categories to the <b>lower right</b> earn a lot per buyer but reach few "
    "households - the classic expansion target. Categories to the upper left are "
    "already universal and cannot grow by penetration."
), unsafe_allow_html=True)

sc = pen.head(80)
fig2 = px.scatter(sc, x="spend_per_buyer", y="penetration_pct",
                  size="spend", hover_name="product_category",
                  labels={"spend_per_buyer": "Spend per buying household ($)",
                          "penetration_pct": "Penetration (%)"},
                  title="Penetration against spend per buyer (bubble = total spend)")
fig2.update_traces(marker=dict(color=theme.ACCENT, opacity=0.55,
                               line=dict(width=0.5, color="white")))
st.plotly_chart(fig2, width="stretch")

# ---------------------------------------------------------------- adoption
st.header("New-to-category adoption")
st.markdown(theme.definition(da.WASHOUT_NOTE), unsafe_allow_html=True)
st.markdown(theme.caveat(da.LEFT_CENSOR_NOTE), unsafe_allow_html=True)

a = st.columns(3)
a[0].metric("Categories measured", r["category_adoption"]["categories_measured"])
a[1].metric("Median adoption rate", f"{r['category_adoption']['median_adoption_rate_pct']}%")
a[2].metric("Adoption events", f"{r['category_adoption']['total_new_adoption_events']:,}")

show = adopt.head(20).sort_values("adoption_rate_pct")
fig3 = px.bar(show, x="adoption_rate_pct", y="product_category", orientation="h",
              hover_data=["eligible_households", "new_adopters"],
              labels={"adoption_rate_pct": "Adoption rate (%)", "product_category": ""},
              title="Adoption rate among eligible households, top categories by adopters")
fig3.update_traces(marker_color=theme.ACCENT)
fig3.update_layout(height=640)
st.plotly_chart(fig3, width="stretch")

# ---------------------------------------------------------------- opportunity
st.header("Prioritised opportunity")
st.markdown(theme.caveat(
    "<b>This is a ranking, not a forecast.</b> Opportunity value = headroom "
    "households × observed spend per adopter × observed repeat rate. It assumes a "
    "non-adopter who could be converted would behave like an observed adopter - "
    "which is exactly the assumption an experiment exists to test."
), unsafe_allow_html=True)

cols = ["product_category", "headroom_households", "adoption_rate_pct",
        "repeat_rate_pct", "spend_per_adopter", "opportunity_value"]
st.dataframe(
    opp.head(15)[cols].style.format({
        "adoption_rate_pct": "{:.1f}%", "repeat_rate_pct": "{:.1f}%",
        "spend_per_adopter": "${:,.2f}", "opportunity_value": "${:,.0f}",
        "headroom_households": "{:,.0f}"}),
    width="stretch", hide_index=True)
