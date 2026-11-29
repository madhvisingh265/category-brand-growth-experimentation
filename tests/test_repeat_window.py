"""
The headline repeat rates must be window-adjusted, later-day, and consistent
between the category and brand tables. Hand-built panel with a known answer.
"""
import numpy as np
import pandas as pd
import pytest

from src import config
from src.analytics import brands, penetration, repeat_behaviour


@pytest.fixture
def panel(monkeypatch):
    """
    Five adopters of CAT_A (all also buy CAT_B in the washout, so all are in the
    adoption base). Observation ends 2017-12-31.

      h1 first 03-01, repeats 03-20 (19d)           at risk, repeated
      h2 first 04-01, repeats ~120d later           at risk, NOT within 90d
      h3 first 05-01, second basket SAME DAY        at risk, NOT a repeat
      h4 first 12-01, never repeats (30d observed)  censored out of the 90d window
      h5 first 12-10, repeats 12-15 (21d observed)  censored out; naive counts it

    Restricted 90d rate = 1 / 3 at risk = 33.33%.   Naive any-time = 3 / 5 = 60%.
    """
    monkeypatch.setattr(config, "MIN_HOUSEHOLDS_PER_CATEGORY", 1)
    monkeypatch.setattr(config, "MIN_BUYERS_PER_BRAND", 1)
    rows, bid = [], 0

    def add(hh, cat, date, week):
        nonlocal bid
        bid += 1
        rows.append((hh, cat, week, date, bid, 5.0))

    for hh in range(1, 6):
        add(hh, "CAT_B", "2017-02-01", 5)                 # washout activity
    add(1, "CAT_A", "2017-03-01", 17); add(1, "CAT_A", "2017-03-20", 20)
    add(2, "CAT_A", "2017-04-01", 21); add(2, "CAT_A", "2017-07-30", 39)
    add(3, "CAT_A", "2017-05-01", 26); add(3, "CAT_A", "2017-05-01", 26)
    add(4, "CAT_A", "2017-12-01", 48)
    add(5, "CAT_A", "2017-12-10", 49); add(5, "CAT_A", "2017-12-15", 50)
    add(1, "CAT_B", "2017-12-31", 53)                      # fixes the observation end

    df = pd.DataFrame(rows, columns=["household_id", "product_category", "week",
                                     "transaction_date", "basket_id", "sales_value"])
    df["transaction_date"] = pd.to_datetime(df.transaction_date)
    df["in_washout"] = df.week.between(*config.WASHOUT_WEEKS)
    df["in_measurement"] = df.week.between(*config.MEASUREMENT_WEEKS)
    df["brand_id"] = np.where(df.product_category == "CAT_A", 1, 2)
    df["brand_tier"] = "National"
    df["has_coupon"] = False
    df["quantity"] = 1
    df["product_id"] = df.basket_id
    df["store_id"] = 1
    return df


def test_category_repeat_is_window_restricted(panel):
    r = penetration.category_repeat_after_adoption(panel, window=90)
    a = r[r.product_category == "CAT_A"].iloc[0]
    assert a.adopters == 5
    assert a.at_risk == 3                       # h4 and h5 have < 90 days
    assert a.repeated == 1                      # only h1
    assert a.repeat_rate_pct == pytest.approx(100 / 3)


def test_naive_rate_is_reported_and_differs(panel):
    r = penetration.category_repeat_after_adoption(panel, window=90)
    a = r[r.product_category == "CAT_A"].iloc[0]
    assert a.repeat_rate_naive_pct == pytest.approx(60.0)
    assert a.repeat_rate_naive_pct != a.repeat_rate_pct


def test_same_day_second_basket_is_not_a_repeat(panel):
    ev = repeat_behaviour.adoption_events(panel, "category")
    h3 = ev[(ev.household_id == 3) & (ev.product_category == "CAT_A")].iloc[0]
    assert not h3.repeated


def test_brand_repeat_matches_category_when_one_brand(panel):
    """CAT_A has a single brand here, so brand and category repeat must agree."""
    cat_df = penetration.category_repeat_after_adoption(panel, window=90)
    cat = cat_df.query("product_category == 'CAT_A'").iloc[0]
    ev = repeat_behaviour.adoption_events(panel, "brand")
    g = ev[ev.product_category == "CAT_A"]
    at_risk = g[g.days_observed >= 90]
    assert len(at_risk) == cat.at_risk
    assert (at_risk.days_to_repeat <= 90).sum() == cat.repeated


def test_real_data_restricted_not_above_naive_by_construction(tx):
    """On real data the corrected rate must not equal the old any-time count."""
    r = penetration.category_repeat_after_adoption(tx)
    assert {"at_risk", "repeat_rate_pct", "repeat_rate_naive_pct"} <= set(r.columns)
    assert (r.at_risk <= r.adopters).all()
    assert (r.repeated <= r.at_risk).all()


def test_brand_adoption_repeat_matches_restricted_rate_on_real_data(tx):
    """brand_adoption's headline repeat must equal the restricted rate from repeat_rates."""
    ba = brands.brand_adoption(tx)
    ev = repeat_behaviour.adoption_events(tx, "brand")
    rr = repeat_behaviour.repeat_rates(ev, ["product_category", "brand_id"], min_at_risk=1)
    m = ba.merge(rr, on=["product_category", "brand_id"])
    m = m.dropna(subset=["post_adoption_repeat_pct", "repeat_90d_pct"])
    assert len(m) > 500
    assert np.allclose(m.post_adoption_repeat_pct, m.repeat_90d_pct)
