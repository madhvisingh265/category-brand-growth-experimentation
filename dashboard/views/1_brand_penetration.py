"""Brand penetration and new-to-brand adoption."""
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

st.title("Brand Penetration and Adoption")

r = da.results()
bpen = da.csv("brand_penetration")
badopt = da.csv("brand_adoption")
rep = da.csv("brand_repertoire")
cats = da.csv("brand_analysable_categories")

st.markdown(theme.caveat(da.BRAND_NOTE), unsafe_allow_html=True)

bp = r["brand_proxy"]
c = st.columns(4)
c[0].metric("Distinct brand proxies", f"{bp['distinct_manufacturer_ids']:,}")
c[1].metric("Categories supporting brand analysis", bp["categories_supporting_brand_analysis"])
c[2].metric("Median brands per category", f"{bp['median_brands_per_category']:.0f}")
c[3].metric("Category-brand pairs measured", f"{r['brand_adoption']['category_brand_pairs_measured']:,}")

st.markdown(
    "The `brand` column is a two-value tier flag - "
    f"**{bp['brand_column_values'].get('National', 0):,}** National lines against "
    f"**{bp['brand_column_values'].get('Private', 0):,}** Private. That cannot "
    "support brand analysis, so manufacturer identity within a category is used "
    "instead."
)

with st.expander("Which categories were excluded from brand analysis, and why"):
    ex = cats[~cats.analysable][["product_category", "brands", "buyers",
                                 "top_brand_line_share", "excluded_reason"]]
    st.dataframe(ex.style.format({"top_brand_line_share": "{:.1%}", "buyers": "{:,.0f}"}),
                 width="stretch", hide_index=True, height=300)
    st.caption(
        "Categories where one manufacturer covers more than 70% of lines are "
        "excluded. In those, a 'brand adoption rate' merely restates the category "
        "adoption rate — an artefact, not a finding. Two codes drive much of this: "
        "code 69 is the retailer's private label (a genuine single brand spanning "
        "205 categories), and code 2 is unbranded fresh produce."
    )

# ---------------------------------------------------------------- within category
st.header("Brand share within a category")
st.markdown(theme.definition(
    "<b>The denominator is the point.</b> Brand penetration is computed among "
    "households that bought <b>the category</b>, not among all households. "
    "Dividing by all households conflates 'people do not buy this category' with "
    "'people buy the category but not this brand' — only the second is a brand "
    "problem, and only the second is fixable by brand marketing."
), unsafe_allow_html=True)

ok = sorted(cats[cats.analysable].sort_values("spend", ascending=False).product_category)
default = cats[cats.analysable].sort_values("spend", ascending=False).product_category.iloc[0]
pick = st.selectbox("Category", ok, index=ok.index(default))

sub = bpen[(bpen.product_category == pick) & bpen.reportable].head(12).copy()
sub["brand"] = "Brand " + sub.brand_id.astype(int).astype(str) + " (" + sub.brand_tier + ")"
sub["value_minus_buyer_share_pp"] = sub.value_share_pct - sub.penetration_among_category_buyers_pct

if sub.empty:
    st.info("No brand in this category clears the minimum-buyer threshold.")
else:
    m = sub.melt(id_vars="brand",
                 value_vars=["penetration_among_category_buyers_pct", "value_share_pct"],
                 var_name="metric", value_name="pct")
    m["metric"] = m.metric.map({
        "penetration_among_category_buyers_pct": "Buyer penetration",
        "value_share_pct": "Value share"})
    fig = px.bar(m, x="pct", y="brand", color="metric", barmode="group",
                 orientation="h", labels={"pct": "%", "brand": ""},
                 title=f"{pick}: buyer penetration against value share")
    fig.update_layout(height=max(360, 42 * len(sub)))
    st.plotly_chart(fig, width="stretch")
    st.markdown(theme.definition(
        "A brand whose <b>value share exceeds its buyer penetration</b> is a "
        "heavy-buyer brand: fewer households, more spend each. The reverse is a "
        "broad, light-purchase brand. The gap is the <code>value_minus_buyer_"
        "share_pp</code> column below."
    ), unsafe_allow_html=True)
    st.dataframe(
        sub[["brand", "buyers", "category_buyers",
             "penetration_among_category_buyers_pct", "value_share_pct",
             "value_minus_buyer_share_pp", "spend_per_buyer"]].style.format({
            "penetration_among_category_buyers_pct": "{:.1f}%",
            "value_share_pct": "{:.1f}%", "value_minus_buyer_share_pp": "{:+.1f}",
            "spend_per_buyer": "${:,.2f}", "buyers": "{:,.0f}",
            "category_buyers": "{:,.0f}"}),
        width="stretch", hide_index=True)

# ---------------------------------------------------------------- new to brand
st.header("New-to-brand adoption")
st.markdown(theme.definition(
    "Existing <b>category</b> buyers who had not bought a given brand during the "
    "look-back, and then did. This is the metric a 'new-to-brand' growth target "
    "actually describes."
), unsafe_allow_html=True)

b = st.columns(3)
ba = r["brand_adoption"]
b[0].metric("Median brand adoption rate", f"{ba['median_brand_adoption_rate_pct']}%")
b[1].metric("Median post-adoption repeat", f"{ba['median_post_adoption_repeat_pct']}%")
b[2].metric("Median coupon-assisted", f"{ba['median_coupon_assisted_pct']}%")

st.markdown(theme.caveat(
    f"<b>How to read the repeat figure.</b> The median category-brand pair shows "
    f"<b>{ba['median_post_adoption_repeat_pct']}%</b> of new triers returning on a later "
    "day within 90 days. Only triers observed for at least 90 days are counted, so "
    "December triers do not drag the rate down. The naive any-time rate is in the "
    "underlying table for comparison."
), unsafe_allow_html=True)
st.markdown(
    "A first purchase that never repeats is a discount, not adoption. Any trial "
    "incentive has to be judged on repeat at full price, not on the trial itself."
)

top = badopt.head(20).copy()
top["label"] = (top.product_category.str.slice(0, 22) + " · brand "
                + top.brand_id.astype(int).astype(str))
fig2 = px.scatter(top, x="brand_adoption_rate_pct", y="post_adoption_repeat_pct",
                  size="new_brand_adopters", hover_name="label",
                  labels={"brand_adoption_rate_pct": "First-time brand adoption (%)",
                          "post_adoption_repeat_pct": "Repeat after adoption (%)"},
                  title="Trial against stickiness (bubble = adopters)")
fig2.update_traces(marker=dict(color=theme.ACCENT, opacity=0.6,
                               line=dict(width=0.5, color="white")))
st.plotly_chart(fig2, width="stretch")
st.caption("Upper right is the ideal: brands that are both easy to try and sticky "
           "once tried. Lower right wins trials it cannot keep.")

# ---------------------------------------------------------------- repertoire
st.header("Switching categories against habit categories")
st.markdown(theme.definition(
    "<b>Loyalty share</b> = the share of a household's category spend going to its "
    "single largest brand, averaged across households. High repertoire with low "
    "loyalty share means shoppers already switch, so a trial incentive is "
    "plausible. High loyalty share means switching is expensive and defending "
    "share matters more than recruiting."
), unsafe_allow_html=True)

rp = r["repertoire"]
d = st.columns(3)
d[0].metric("Switching categories", rp["switching_categories"])
d[1].metric("Habit categories", rp["habit_categories"])
d[2].metric("Median loyalty share", f"{rp['median_loyalty_share']:.1%}")

fig3 = px.scatter(rep, x="pct_multibrand", y="mean_loyalty_share",
                  color="behaviour", hover_name="product_category",
                  size="households",
                  labels={"pct_multibrand": "Households buying >1 brand (%)",
                          "mean_loyalty_share": "Mean loyalty share"},
                  title="Where switching actually happens")
st.plotly_chart(fig3, width="stretch")

st.markdown(
    f"Only **{rp['switching_categories']}** of {rp['categories_profiled']} profiled "
    f"categories behave as switching categories, against **{rp['habit_categories']}** "
    "habit categories with a median loyalty share of "
    f"**{rp['median_loyalty_share']:.0%}**. Brand-switching programmes should be "
    "aimed at the first group; in the second, the same budget is better spent "
    "defending the share already held."
)
