"""Experiment planner: design, power, feasibility and a readout calculator."""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_HERE = _Path(__file__).resolve()
for _p in (_HERE.parents[1], _HERE.parents[2]):
    if str(_p) not in _sys.path:
        _sys.path.insert(0, str(_p))


import streamlit as st

from src.analytics import experiments as X
import data_access as da
import theme

st.title("Experiment Planner")

r = da.results()
designs = da.designs()
b = r["experiment_baselines"]

st.markdown(theme.caveat(
    "<b>Nothing on this page has been run.</b> These are designs with success and "
    "stopping rules fixed in advance, sized against baselines measured in the data. "
    "Committing to the decision rule before seeing a result is what stops an "
    "experiment being explained away afterwards."
), unsafe_allow_html=True)

st.header("Can this dataset power the designs?")
st.markdown(theme.definition(
    "A design is <b>feasible</b> only if the eligible pool in this panel is large enough "
    "to detect a 15% relative lift at 80% power. Where it is not, the honest "
    "conclusion is that the experiment must run on live traffic, not that the lift "
    "is absent."
), unsafe_allow_html=True)

feas = r["experiment_feasibility"]
st.dataframe([{
    "Design": f"{f['code']}. {f['name']}",
    "Baseline rate": f"{f['baseline_rate_pct']:.2f}%",
    "Per-arm n for +15%": f"{f['n_per_arm_for_15pct_lift']:,}",
    "Eligible pool": f"{f['eligible_pool']:,}",
    "Feasible here": "Yes" if f["feasible_in_this_dataset"] else "No",
    "Smallest detectable lift (pool split in two)": f"{f['mde_with_available_pool_relative_pct']:.0f}%",
} for f in feas], width="stretch", hide_index=True)

st.markdown(
    "Design C is feasible because its baseline attach rate is high. Designs A and B "
    "are not: first-time category and brand adoption run at roughly 8% and under 2%, "
    "so detecting a 15% relative lift would need several times the eligible pool. "
    "Live traffic, or a much larger panel, is needed for those two."
)

st.header("Design detail")
choice = st.radio("Design", [f"{d['code']}. {d['name']}" for d in designs], horizontal=False)
d = designs[[f"{x['code']}. {x['name']}" for x in designs].index(choice)]

st.subheader("Business objective")
st.write(d["business_objective"])
st.subheader("Hypothesis")
st.write(d["hypothesis"])

c1, c2 = st.columns(2)
with c1:
    st.subheader("Audience and eligibility")
    st.write(d["target_audience"])
    for e in d["eligibility_criteria"]:
        st.markdown(f"- {e}")
    st.subheader("Randomisation")
    st.write(d["randomisation_unit"])
with c2:
    st.subheader("Control")
    st.write(d["control_group"])
    st.subheader("Treatment")
    st.write(d["treatment_group"])

st.subheader("Metrics")
st.markdown(f"**Primary:** {d['primary_kpi']}  \n{d['primary_kpi_definition']}")
st.markdown("**Secondary:**")
for k in d["secondary_kpis"]:
    st.markdown(f"- {k}")
st.markdown("**Guardrails (any breach stops the test):**")
for g in d["guardrail_metrics"]:
    st.markdown(f"- {g}")

st.subheader("Statistics")
s = d["sizing"].get("primary_attach_rate", d["sizing"])
st.markdown(
    f"Baseline **{s['baseline_rate']:.2%}**, target **{s['target_rate']:.2%}** "
    f"(+{s['absolute_lift_pp']:.2f} pp, +15% relative). Per arm **{s['n_per_arm']:,}**, "
    f"total **{s['n_total']:,}**, alpha {s['alpha']}, power {s['power']}. "
    f"Test: {d['statistical_test']}"
)
st.write(d["success_criteria"])
st.markdown("**Stopping rules:**")
for x in d["stopping_criteria"]:
    st.markdown(f"- {x}")
st.markdown("**Threats to validity:**")
for x in d["threats_to_validity"]:
    st.markdown(f"- {x}")

st.header("Readout calculator")
st.markdown(theme.definition(
    "Enter the results of a <b>completed</b> test. The calculator analyses the numbers "
    "you supply. It does not analyse any experiment in this repository, because none "
    "has been run."
), unsafe_allow_html=True)
a, bb = st.columns(2)
with a:
    xc = st.number_input("Control: converted households", min_value=0, value=200, step=1)
    nc = st.number_input("Control: households randomised", min_value=1, value=5000, step=1)
with bb:
    xt = st.number_input("Treatment: converted households", min_value=0, value=240, step=1)
    nt = st.number_input("Treatment: households randomised", min_value=1, value=5000, step=1)
alpha = st.select_slider("Significance level", [0.01, 0.05, 0.10], value=0.05)

if xc > nc or xt > nt:
    st.error("Converted households cannot exceed households randomised.")
else:
    out = X.analyse_two_proportions(int(xc), int(nc), int(xt), int(nt), alpha)
    m = st.columns(3)
    m[0].metric("Relative lift", f"{out['relative_lift_pct']:.1f}%" if out["relative_lift_pct"] is not None else "n/a")
    m[1].metric("p-value", f"{out['p_value']:.4f}")
    m[2].metric("Significant", "Yes" if out["significant"] else "No")
    st.write(f"95% confidence interval for the difference: "
             f"**{out['ci_lower_pp']:+.2f} to {out['ci_upper_pp']:+.2f} percentage points**.")
    st.caption(out["note"])

st.header("Sample size calculator")
p = st.slider("Baseline conversion rate (%)", 0.5, 90.0, float(round(100 * b["category_adoption_rate"], 1)), 0.5) / 100
lift = st.slider("Relative lift to detect (%)", 2, 100, 15, 1) / 100
pw = st.select_slider("Power", [0.70, 0.80, 0.90], value=0.80)
try:
    res = X.sample_size_two_proportions(p, lift, power=pw)
    pool = st.number_input("Eligible households available", min_value=1, value=2000, step=100)
    st.metric("Per-arm sample size", f"{res['n_per_arm']:,}")
    dur = X.duration_weeks(res["n_total"], int(pool))
    if dur["feasible"]:
        st.write(f"Uses **{dur['pool_utilisation_pct']:.0f}%** of the pool. "
                 f"Recommended duration: **{dur['recommended_weeks']} weeks**.")
    else:
        st.warning("This pool cannot power the test at this lift. Either the lift must be "
                   "larger, the baseline higher, or the test must run on live traffic.")
except ValueError as exc:
    st.error(str(exc))
