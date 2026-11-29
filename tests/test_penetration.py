"""Denominators. Most penetration errors are denominator errors."""
import pandas as pd

from src import config
from src.analytics import penetration


def test_toy_adoption_denominator_is_exact(toy):
    """
    Hand-checked: eligible for CAT_A is {hh2, hh3}; both adopt; rate = 100%.
    hh1 bought CAT_A in the washout so is excluded. hh4 never shops in the
    measurement window so is not in the adoption base at all.
    """
    bases = penetration.household_bases(toy)
    assert bases["adoption_base"] == {1, 2, 3}

    old = config.MIN_HOUSEHOLDS_PER_CATEGORY
    config.MIN_HOUSEHOLDS_PER_CATEGORY = 1
    try:
        a = penetration.category_adoption(toy)
    finally:
        config.MIN_HOUSEHOLDS_PER_CATEGORY = old

    row = a[a.product_category == "CAT_A"].iloc[0]
    assert row.eligible_households == 2
    assert row.new_adopters == 2
    assert row.adoption_rate_pct == 100.0


def test_washout_buyers_are_never_adopters(tx):
    """A household that bought the category in the washout cannot adopt it."""
    bases = penetration.household_bases(tx)
    base = bases["adoption_base"]
    wash = tx[tx.in_washout]
    prior = wash.groupby("product_category")["household_id"].apply(set)
    adopt = penetration.category_adoption(tx)
    for _, r in adopt.head(25).iterrows():
        eligible = base - prior.get(r.product_category, set())
        assert r.eligible_households == len(eligible)


def test_adoption_rate_is_bounded(tx):
    a = penetration.category_adoption(tx)
    assert (a.adoption_rate_pct >= 0).all()
    assert (a.adoption_rate_pct <= 100).all()
    assert (a.new_adopters <= a.eligible_households).all()


def test_penetration_denominator_is_all_households(tx):
    pen = penetration.category_penetration(tx)
    n = tx.household_id.nunique()
    assert (pen.denominator == n).all()
    assert (pen.buyers <= n).all()
    assert (pen.penetration_pct <= 100).all()


def test_penetration_matches_direct_recount(tx):
    """Independent recomputation in plain pandas, not via the module."""
    pen = penetration.category_penetration(tx).set_index("product_category")
    direct = tx.groupby("product_category")["household_id"].nunique()
    for cat in direct.sort_values(ascending=False).head(20).index:
        assert pen.loc[cat, "buyers"] == direct.loc[cat]


def test_spend_shares_sum_to_100(tx):
    pen = penetration.category_penetration(tx)
    assert abs(pen.spend_share_pct.sum() - 100) < 0.01


def test_headroom_is_non_negative(tx):
    pen = penetration.category_penetration(tx)
    adopt = penetration.category_adoption(tx)
    rep = penetration.category_repeat_after_adoption(tx)
    opp = penetration.penetration_opportunity(pen, adopt, rep)
    assert (opp.headroom_households >= 0).all()


def test_no_future_leakage_into_washout(tx):
    """Washout rows must all fall inside the washout week range."""
    assert tx.loc[tx.in_washout, "week"].between(*config.WASHOUT_WEEKS).all()
    assert tx.loc[tx.in_measurement, "week"].between(*config.MEASUREMENT_WEEKS).all()
