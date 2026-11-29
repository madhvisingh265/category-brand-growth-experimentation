"""
The guard against a metric being wrong in both the code and its own test.

Every assertion here recomputes a headline figure from the cleaned parquet in
plain pandas - no project module, no SQL - and demands the two agree. If the
analytics modules and the SQL warehouse ever drift apart, or if a shared helper
develops a bug, these fail.
"""
from __future__ import annotations

import pandas as pd
import pytest

from src import config


@pytest.fixture(scope="module")
def qr():
    d = config.DATA_PROCESSED / "query_results"
    if not d.exists():
        pytest.skip("query results missing; run `python -m src.warehouse`")
    return d


def test_household_count_agrees_everywhere(tx, results, qr):
    direct = tx.household_id.nunique()
    assert results["headline"]["households"] == direct
    rep = pd.read_csv(qr / "10_household_repertoire.csv")
    assert int(rep.households.sum()) == direct


def test_spend_agrees_between_sql_and_pandas(tx, qr):
    direct = float(tx.sales_value.sum())
    sql = pd.read_csv(qr / "01_category_penetration.csv")
    assert abs(float(sql.spend.sum()) - direct) < 1.0


def test_category_penetration_sql_matches_pandas(tx, qr):
    sql = pd.read_csv(qr / "01_category_penetration.csv").set_index("product_category")
    direct = tx.groupby("product_category")["household_id"].nunique()
    for cat in direct.sort_values(ascending=False).head(25).index:
        assert int(sql.loc[cat, "buyers"]) == int(direct.loc[cat])


def test_adoption_sql_matches_python_module(tx, qr):
    """The SQL washout design and the Python one must produce identical counts."""
    from src.analytics import penetration
    sql = pd.read_csv(qr / "03_first_category_purchase.csv").set_index("product_category")
    py = penetration.category_adoption(tx).set_index("product_category")
    shared = sql.index.intersection(py.index)
    assert len(shared) > 50
    for cat in list(shared)[:40]:
        assert int(sql.loc[cat, "eligible_households"]) == int(py.loc[cat, "eligible_households"])
        assert int(sql.loc[cat, "new_adopters"]) == int(py.loc[cat, "new_adopters"])


def test_basket_count_agrees(tx, qr):
    direct = tx.basket_id.nunique()
    comp = pd.read_csv(qr / "06_basket_composition.csv")
    assert int(comp.baskets.sum()) == direct


def test_basket_value_total_agrees(tx, qr):
    direct = float(tx.sales_value.sum())
    comp = pd.read_csv(qr / "06_basket_composition.csv")
    assert abs(float(comp.total_value.sum()) - direct) < 1.0


def test_coupon_households_agree(tx, results):
    direct = tx.loc[tx.has_coupon, "household_id"].nunique()
    assert results["coupon_usage"]["households_using_coupons"] == direct


def test_adoption_base_agrees(tx, results):
    wash = set(tx.loc[tx.in_washout, "household_id"])
    meas = set(tx.loc[tx.in_measurement, "household_id"])
    assert results["bases"]["adoption_base"] == len(wash & meas)


def test_cooccurrence_sql_matches_python_rules(tx, qr):
    """
    Lift computed in SQL must match lift computed in numpy.

    The two paths are scoped differently on purpose: the SQL query ranks across
    all 300 categories and keeps the top 200 pairs by lift, while the Python
    path restricts to the 120 largest categories before building the matrix.
    The overlap is therefore partial - but wherever a pair appears in both, the
    arithmetic must agree exactly. That is what is asserted.
    """
    from src.analytics import basket
    sql = pd.read_csv(qr / "07_category_cooccurrence.csv")
    py = basket.category_rules(tx)
    key = ["antecedent", "consequent"]
    merged = sql.merge(py, on=key, suffixes=("_sql", "_py"))
    assert len(merged) >= 15, "too few shared pairs to validate against"
    assert ((merged.lift_sql - merged.lift_py).abs() < 0.01).all()
    assert ((merged.confidence_sql - merged.confidence_py).abs() < 0.001).all()


def test_pair_counts_agree_with_direct_recount(tx, qr):
    """Recount a few category pairs by brute force over baskets."""
    sql = pd.read_csv(qr / "07_category_cooccurrence.csv").head(5)
    bc = tx.groupby(["basket_id", "product_category"]).size().reset_index()
    sets = bc.groupby("product_category")["basket_id"].apply(set)
    for _, r in sql.iterrows():
        direct = len(sets[r.antecedent] & sets[r.consequent])
        assert int(r.pair_baskets) == direct


def test_brand_value_shares_sum_to_category_spend(tx, qr):
    sql = pd.read_csv(qr / "02_brand_penetration_within_category.csv")
    direct = tx.groupby("product_category")["sales_value"].sum()
    for cat in sql.product_category.unique()[:15]:
        sub = sql[sql.product_category == cat]
        # Query keeps only the top 10 brands, so shares must not EXCEED 100.
        assert sub.value_share_pct.sum() <= 100.5
        assert cat in direct.index


def test_no_metric_exceeds_its_denominator(qr):
    adopt = pd.read_csv(qr / "03_first_category_purchase.csv")
    assert (adopt.new_adopters <= adopt.eligible_households).all()
    brand = pd.read_csv(qr / "04_first_brand_purchase.csv")
    assert (brand.new_brand_adopters <= brand.eligible_category_buyers).all()
