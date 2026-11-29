"""Brand proxy behaviour, especially the concentration guard."""
from src import config
from src.analytics import brands


def test_brand_penetration_denominator_is_category_buyers(tx):
    bp = brands.brand_penetration(tx)
    direct = tx.groupby("product_category")["household_id"].nunique()
    sample = bp[bp.reportable].head(40)
    for _, r in sample.iterrows():
        assert r.category_buyers == direct.loc[r.product_category]
        assert r.buyers <= r.category_buyers


def test_brand_penetration_bounded(tx):
    bp = brands.brand_penetration(tx)
    assert (bp.penetration_among_category_buyers_pct <= 100).all()
    assert (bp.value_share_pct <= 100.001).all()


def test_value_shares_sum_to_100_within_category(tx):
    bp = brands.brand_penetration(tx)
    s = bp.groupby("product_category").value_share_pct.sum()
    assert ((s - 100).abs() < 0.1).all()


def test_concentration_guard_excludes_single_brand_categories(tx):
    """
    The guard exists because some categories are served by one manufacturer
    code, where brand adoption merely restates category adoption.
    """
    a = brands.analysable_categories(tx)
    dominated = a[a.top_brand_line_share >= config.MAX_TOP_BRAND_SHARE]
    assert len(dominated) > 0, "expected some dominated categories in this data"

    # Dominance alone is disqualifying, whatever else is true of the category.
    assert not dominated.analysable.any()
    assert not dominated.brand_differentiated.any()

    # The reason label is reported by precedence: a category that ALSO lacks
    # buyers or brands is labelled with that first, because it is the more
    # basic failure. Dominance is the stated reason only when it is the ONLY
    # failing gate.
    only_dominance = dominated[dominated.enough_buyers & dominated.enough_brands]
    assert len(only_dominance) > 0
    assert (only_dominance.excluded_reason.str.contains("single brand")).all()


def test_brand_adoption_only_covers_analysable_categories(tx):
    a = brands.analysable_categories(tx)
    ok = set(a[a.analysable].product_category)
    ba = brands.brand_adoption(tx)
    assert set(ba.product_category).issubset(ok)


def test_brand_adoption_bounded(tx):
    ba = brands.brand_adoption(tx)
    assert (ba.brand_adoption_rate_pct <= 100).all()
    assert (ba.new_brand_adopters <= ba.eligible_category_buyers).all()
    assert (ba.adopters_repeating <= ba.new_brand_adopters).all()


def test_repertoire_shares_are_valid(tx):
    rep = brands.brand_repertoire(tx)
    assert (rep.mean_loyalty_share <= 1.0001).all()
    assert (rep.mean_loyalty_share > 0).all()
    assert (rep.pct_multibrand.between(0, 100)).all()
    assert (rep.mean_brands_per_household >= 1).all()


def test_untried_base_non_negative(tx):
    ba = brands.brand_adoption(tx)
    bp = brands.brand_penetration(tx)
    rep = brands.brand_repertoire(tx)
    opp = brands.brand_opportunity(ba, bp, rep)
    assert (opp.untried_households >= 0).all()
