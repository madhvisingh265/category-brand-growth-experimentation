"""Association rule arithmetic."""
import pandas as pd
import pytest

from src.analytics import basket


def test_lift_is_symmetric_confidence_is_not(tx):
    rules = basket.category_rules(tx)
    idx = {(r.antecedent, r.consequent): r for r in rules.itertuples()}
    checked = 0
    for (a, c), r in list(idx.items())[:400]:
        rev = idx.get((c, a))
        if rev is None:
            continue
        assert r.lift == pytest.approx(rev.lift, rel=1e-6), "lift must be symmetric"
        checked += 1
    assert checked > 0, "expected some bidirectional pairs"


def test_confidence_equals_support_ratio(tx):
    rules = basket.category_rules(tx).head(200)
    calc = rules.support / rules.antecedent_support
    assert ((calc - rules.confidence).abs() < 1e-6).all()


def test_lift_equals_confidence_over_consequent_support(tx):
    rules = basket.category_rules(tx).head(200)
    calc = rules.confidence / rules.consequent_support
    assert ((calc - rules.lift).abs() < 1e-6).all()


def test_probabilities_are_bounded(tx):
    rules = basket.category_rules(tx)
    assert (rules.support.between(0, 1)).all()
    assert (rules.confidence.between(0, 1)).all()
    assert (rules.lift > 0).all()


def test_thresholds_are_respected(tx):
    from src import config
    rules = basket.category_rules(tx)
    assert (rules.pair_baskets >= config.MIN_PAIR_BASKETS).all()
    assert (rules.support >= config.MIN_SUPPORT - 1e-12).all()
    assert (rules.confidence >= config.MIN_CONFIDENCE - 1e-12).all()
    assert (rules.lift >= config.MIN_LIFT - 1e-12).all()


def test_no_self_pairs(tx):
    rules = basket.category_rules(tx)
    assert (rules.antecedent != rules.consequent).all()


def test_basket_profile_is_internally_consistent(tx):
    prof = basket.basket_profile(tx)
    assert prof["baskets"] == tx.basket_id.nunique()
    assert 0 <= prof["single_category_pct"] <= 100
    assert prof["mean_categories_per_basket"] >= 1
