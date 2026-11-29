"""The cleaning rules are the analysis; these assert they actually applied."""
import json

import pytest

from src import config


@pytest.fixture(scope="module")
def dq():
    path = config.DATA_PROCESSED / "dq_report.json"
    if not path.exists():
        pytest.skip("dq_report.json missing; run `python -m src.clean`")
    return json.loads(path.read_text())


def test_row_count_matches_published(dq):
    assert dq["raw_transaction_rows"] == config.EXPECTED_ROWS["transactions"]


def test_household_count_matches_published(dq):
    assert dq["raw_households"] == config.EXPECTED_HOUSEHOLDS


def test_no_duplicate_transaction_rows(dq):
    assert dq["exact_duplicate_transaction_rows"] == 0


def test_fuel_is_excluded(tx):
    assert not tx.department.isin(config.EXCLUDED_DEPARTMENTS).any()


def test_excluded_categories_are_gone(tx):
    assert not tx.product_category.isin(config.EXCLUDED_CATEGORIES).any()


def test_no_null_categories_in_analysis_table(tx):
    assert tx.product_category.notna().all()


def test_fuel_exclusion_removed_the_quantity_outliers(tx, dq):
    """Fuel carried quantities up to 89,638 against a basket median of 1."""
    assert dq["exclusions"]["fuel_department"]["max_quantity_observed"] > 10_000
    assert tx.quantity.max() < 10_000


def test_discount_sign_convention_is_positive(dq):
    """Getting this backwards silently inverts every promotion metric."""
    conv = dq["discount_sign_convention"]
    assert conv["coupon_disc_negative_rows"] == 0
    assert conv["retail_disc_negative_rows"] == 0


def test_derived_flags_are_consistent(tx):
    assert (tx.loc[tx.has_coupon, ["coupon_disc", "coupon_match_disc"]].sum(axis=1) > 0).all()
    assert not (tx.in_washout & tx.in_measurement).any(), "windows must not overlap"


def test_gross_value_identity(tx):
    """gross_value = sales_value + total_discount, exactly."""
    diff = (tx.gross_value - (tx.sales_value + tx.total_discount)).abs().max()
    assert diff < 1e-6


def test_exclusions_are_small_in_rows_but_material_in_spend(dq):
    """Fuel is few rows and a lot of money - the report must show both."""
    assert dq["pct_rows_excluded"] < 5
    assert dq["pct_spend_excluded"] > 5
