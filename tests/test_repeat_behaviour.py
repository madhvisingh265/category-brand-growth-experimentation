"""Right-censoring and Kaplan-Meier. Getting censoring wrong always biases
repeat rates downwards, so these are the tests that matter most here."""
import numpy as np
import pandas as pd
import pytest

from src.analytics import repeat_behaviour as rb


@pytest.fixture
def ev():
    """
    Five adopters with hand-computed answers for a 30-day window.

      A repeats on day 10, observed 100 days  -> at risk, repeated
      B repeats on day 45, observed 100 days  -> at risk, NOT within 30
      C no repeat,         observed 100 days  -> at risk, not repeated
      D repeats on day  5, observed  10 days  -> at risk? no (10 < 30)
      E no repeat,         observed   7 days  -> not at risk

    at_risk_30d = {A, B, C} = 3; repeats within 30 among them = {A} = 1
    restricted rate = 33.33%.  Naive rate = 2/5 = 40% - which would wrongly
    credit D, a household observed for only 10 days.
    """
    return pd.DataFrame({
        "product_category": ["X"] * 5,
        "days_to_repeat": [10, 45, np.nan, 5, np.nan],
        "days_observed": [100, 100, 100, 10, 7],
        "repeated": [True, True, False, True, False],
    })


def test_restricted_rate_uses_only_at_risk_households(ev):
    out = rb.repeat_rates(ev, ["product_category"], windows=(30,), min_at_risk=1)
    row = out.iloc[0]
    assert row.at_risk_30d == 3
    assert row.repeat_30d_pct == pytest.approx(100 * 1 / 3, rel=1e-6)
    assert row.censored_out_30d == 2


def test_naive_rate_is_higher_and_is_the_bias_being_corrected(ev):
    out = rb.repeat_rates(ev, ["product_category"], windows=(30,), min_at_risk=1)
    row = out.iloc[0]
    assert row.repeat_30d_naive_pct == pytest.approx(40.0)
    assert row.repeat_30d_naive_pct > row.repeat_30d_pct


def test_kaplan_meier_is_monotonic_non_decreasing(ev):
    km = rb.kaplan_meier(ev)
    assert (km.cum_repeat_prob.diff().dropna() >= -1e-12).all()
    assert (km.cum_repeat_prob.between(0, 1)).all()


def test_kaplan_meier_at_risk_declines(ev):
    km = rb.kaplan_meier(ev)
    assert (km.at_risk.diff().dropna() <= 0).all()
    assert km.at_risk.iloc[0] == len(ev)


def test_km_with_no_censoring_matches_empirical_cdf():
    """Without censoring, 1 - S(t) must equal the plain empirical proportion."""
    ev = pd.DataFrame({
        "days_to_repeat": [10, 20, 30, 40],
        "days_observed": [100] * 4,
        "repeated": [True] * 4,
    })
    km = rb.kaplan_meier(ev)
    at_20 = km[km.day <= 20].cum_repeat_prob.iloc[-1]
    assert at_20 == pytest.approx(0.5, rel=1e-9)


def test_censoring_summary_counts_add_up(ev):
    s = rb.censoring_summary(ev, windows=(30,))
    assert s["adopters"] == 5
    assert s["at_risk_30d"] + s["excluded_from_30d_window"] == 5


def test_real_adoption_events_have_no_negative_durations(tx):
    e = rb.adoption_events(tx, "category")
    assert (e.days_observed >= 0).all()
    assert (e.days_to_repeat.dropna() >= 0).all()


def test_real_repeat_never_precedes_first_purchase(tx):
    e = rb.adoption_events(tx, "category")
    got = e.dropna(subset=["second_date"])
    assert (got.second_date > got.first_date).all()


def test_adoption_events_exclude_washout_buyers(tx):
    """An event must be a first OBSERVED purchase, not a repeat."""
    e = rb.adoption_events(tx, "category")
    wash = tx[tx.in_washout].groupby("product_category")["household_id"].apply(set)
    sample = e.sample(min(300, len(e)), random_state=0)
    for _, r in sample.iterrows():
        assert r.household_id not in wash.get(r.product_category, set())


def test_restricted_and_naive_rates_are_both_valid_proportions(tx):
    e = rb.adoption_events(tx, "category")
    out = rb.repeat_rates(e, ["product_category"])
    ok = out.dropna(subset=["repeat_90d_pct"])
    assert (ok.repeat_90d_pct.between(0, 100)).all()
    assert (ok.repeat_90d_naive_pct.between(0, 100)).all()
    assert (ok.at_risk_90d <= ok.adopters).all()


def test_censoring_correction_raises_the_rate_on_balance(tx):
    """
    Direction is not guaranteed category by category, and the test does not
    pretend it is.

    Censoring pushes the naive rate DOWN by counting households that ran out of
    window as failures. It can push the other way in a category where many late
    adopters repeat quickly, because the restricted denominator drops those
    successes too. Across categories the first effect dominates, so the median
    difference must be positive - that median is the size of the bias the
    restricted denominator removes.
    """
    e = rb.adoption_events(tx, "category")
    out = rb.repeat_rates(e, ["product_category"]).dropna(subset=["repeat_90d_pct"])
    median_gap = (out.repeat_90d_pct - out.repeat_90d_naive_pct).median()
    assert median_gap > 0
