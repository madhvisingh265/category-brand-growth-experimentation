"""
Data-quality assessment and construction of the analysis table.

    python -m src.clean

Produces
  data/processed/transactions_clean.parquet   one row per transaction line,
                                              product attributes attached,
                                              non-demand lines removed
  data/processed/dq_report.json               the full audit

The cleaning decisions are the analysis. Each exclusion below is counted and
reported so a reader can see exactly what was removed and what it was worth.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import pandas as pd

from src import config


def _load(name: str) -> pd.DataFrame:
    path = config.DATA_RAW / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m src.download_data` first."
        )
    return pd.read_parquet(path)


def main() -> int:
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    dq: dict = {"generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    tx = _load("transactions")
    prod = _load("products")

    # ---------------------------------------------------------------- raw shape
    dq["raw_transaction_rows"] = int(len(tx))
    dq["raw_product_rows"] = int(len(prod))
    dq["raw_households"] = int(tx.household_id.nunique())
    dq["raw_baskets"] = int(tx.basket_id.nunique())
    dq["raw_stores"] = int(tx.store_id.nunique())
    dq["raw_products_transacted"] = int(tx.product_id.nunique())
    dq["raw_sales_value"] = round(float(tx.sales_value.sum()), 2)
    dq["transaction_nulls"] = {c: int(tx[c].isna().sum()) for c in tx.columns}
    dq["product_nulls"] = {c: int(prod[c].isna().sum()) for c in prod.columns}
    dq["exact_duplicate_transaction_rows"] = int(tx.duplicated().sum())

    tx = tx.copy()
    tx["transaction_timestamp"] = pd.to_datetime(tx["transaction_timestamp"])
    tx["transaction_date"] = tx["transaction_timestamp"].dt.normalize()
    dq["date_min"] = str(tx.transaction_date.min().date())
    dq["date_max"] = str(tx.transaction_date.max().date())
    dq["span_days"] = int((tx.transaction_date.max() - tx.transaction_date.min()).days)

    # ------------------------------------------------- week completeness
    wk = tx.groupby("week")["transaction_date"].nunique()
    dq["weeks_observed"] = int(len(wk))
    dq["partial_weeks"] = {int(w): int(wk.loc[w]) for w in wk.index if wk.loc[w] < 7}

    # ------------------------------------------------- discount sign convention
    # The source stores discounts as positive magnitudes. Recorded explicitly
    # because the published dunnhumby files use negative values, and getting
    # this backwards silently inverts every promotion metric.
    dq["discount_sign_convention"] = {
        "retail_disc_negative_rows": int((tx.retail_disc < 0).sum()),
        "retail_disc_positive_rows": int((tx.retail_disc > 0).sum()),
        "coupon_disc_negative_rows": int((tx.coupon_disc < 0).sum()),
        "coupon_disc_positive_rows": int((tx.coupon_disc > 0).sum()),
        "interpretation": "discounts are stored as positive magnitudes",
    }

    # ------------------------------------------------- degenerate lines
    dq["zero_quantity_rows"] = int((tx.quantity == 0).sum())
    dq["zero_sales_value_rows"] = int((tx.sales_value == 0).sum())
    dq["zero_qty_and_zero_value_rows"] = int(((tx.quantity == 0) & (tx.sales_value == 0)).sum())
    dq["free_lines_qty_gt0_value_0"] = int(((tx.quantity > 0) & (tx.sales_value == 0)).sum())
    dq["negative_quantity_rows"] = int((tx.quantity < 0).sum())
    dq["negative_sales_value_rows"] = int((tx.sales_value < 0).sum())

    # ------------------------------------------------- product join
    joined = tx.merge(prod, on="product_id", how="left", validate="many_to_one")
    unmatched = joined.department.isna()
    dq["rows_without_product_match"] = int(unmatched.sum())
    dq["rows_without_product_match_pct"] = round(100 * float(unmatched.mean()), 4)
    dq["spend_without_product_match"] = round(float(joined.loc[unmatched, "sales_value"].sum()), 2)
    joined = joined[~unmatched].copy()

    # ------------------------------------------------- exclusions
    before_rows, before_spend = len(joined), float(joined.sales_value.sum())

    is_excl_dept = joined.department.isin(config.EXCLUDED_DEPARTMENTS)
    is_excl_cat = joined.product_category.isin(config.EXCLUDED_CATEGORIES)
    ptype = joined.product_type.fillna("")
    is_giftcard = False
    for pat in config.EXCLUDED_PRODUCT_TYPE_PATTERNS:
        is_giftcard = is_giftcard | ptype.str.contains(pat, regex=False)
    is_no_cat = joined.product_category.isna()

    dq["exclusions"] = {
        "fuel_department": {
            "rows": int(is_excl_dept.sum()),
            "spend": round(float(joined.loc[is_excl_dept, "sales_value"].sum()), 2),
            "max_quantity_observed": int(joined.loc[is_excl_dept, "quantity"].max())
            if is_excl_dept.any() else 0,
            "reason": "dispensed fuel; quantity is a fractional volume measure, "
                      "not basket units",
        },
        "coupon_misc_items_category": {
            "rows": int(is_excl_cat.sum()),
            "spend": round(float(joined.loc[is_excl_cat, "sales_value"].sum()), 2),
            "reason": "gasoline, gift-card activations and till adjustments; "
                      "financial instruments, not product demand",
        },
        "gift_cards_elsewhere": {
            "rows": int(is_giftcard.sum()),
            "spend": round(float(joined.loc[is_giftcard, "sales_value"].sum()), 2),
            "reason": "stored value, not product demand",
        },
        "null_product_category": {
            "rows": int(is_no_cat.sum()),
            "spend": round(float(joined.loc[is_no_cat, "sales_value"].sum()), 2),
            "reason": "no category attribute; cannot support category analysis",
        },
    }

    drop = is_excl_dept | is_excl_cat | is_giftcard | is_no_cat
    clean = joined[~drop].copy()

    dq["rows_before_exclusions"] = int(before_rows)
    dq["rows_after_exclusions"] = int(len(clean))
    dq["spend_before_exclusions"] = round(before_spend, 2)
    dq["spend_after_exclusions"] = round(float(clean.sales_value.sum()), 2)
    dq["pct_rows_excluded"] = round(100 * (1 - len(clean) / before_rows), 2)
    dq["pct_spend_excluded"] = round(
        100 * (1 - float(clean.sales_value.sum()) / before_spend), 2)

    # ------------------------------------------------- quantity sanity post-exclusion
    dq["post_exclusion_quantity"] = {
        "median": float(clean.quantity.median()),
        "p99": float(clean.quantity.quantile(0.99)),
        "max": int(clean.quantity.max()),
        "rows_qty_gt_100": int((clean.quantity > 100).sum()),
    }

    # ------------------------------------------------- brand proxy audit
    dq["brand_column_values"] = clean.brand.value_counts(dropna=False).to_dict()
    dq["brand_column_is_tier_not_name"] = True
    dq["distinct_manufacturer_ids"] = int(clean[config.BRAND_KEY].nunique())
    per_cat = clean.groupby("product_category")[config.BRAND_KEY].nunique()
    dq["categories_total"] = int(len(per_cat))
    dq["categories_with_min_brands"] = int((per_cat >= config.MIN_BRANDS_PER_CATEGORY).sum())
    dq["median_brands_per_category"] = float(per_cat.median())

    # ------------------------------------------------- derived fields
    clean["total_discount"] = clean.retail_disc + clean.coupon_disc + clean.coupon_match_disc
    clean["has_coupon"] = (clean.coupon_disc > 0) | (clean.coupon_match_disc > 0)
    clean["gross_value"] = clean.sales_value + clean.total_discount
    clean["in_washout"] = clean.week.between(*config.WASHOUT_WEEKS)
    clean["in_measurement"] = clean.week.between(*config.MEASUREMENT_WEEKS)
    clean["brand_id"] = clean[config.BRAND_KEY]
    clean["brand_tier"] = clean["brand"]
    clean["cat_brand"] = (clean.product_category.astype(str) + " | "
                          + clean.brand_id.astype(str))

    # ------------------------------------------------- analysis universe
    dq["analysis_rows"] = int(len(clean))
    dq["analysis_households"] = int(clean.household_id.nunique())
    dq["analysis_baskets"] = int(clean.basket_id.nunique())
    dq["analysis_categories"] = int(clean.product_category.nunique())
    dq["analysis_spend"] = round(float(clean.sales_value.sum()), 2)
    dq["analysis_coupon_lines"] = int(clean.has_coupon.sum())
    dq["analysis_coupon_discount_value"] = round(
        float(clean.loc[clean.has_coupon, ["coupon_disc", "coupon_match_disc"]].sum().sum()), 2)

    wash_hh = set(clean.loc[clean.in_washout, "household_id"].unique())
    meas_hh = set(clean.loc[clean.in_measurement, "household_id"].unique())
    dq["washout_weeks"] = list(config.WASHOUT_WEEKS)
    dq["measurement_weeks"] = list(config.MEASUREMENT_WEEKS)
    dq["households_active_in_washout"] = len(wash_hh)
    dq["households_active_in_measurement"] = len(meas_hh)
    dq["households_in_both"] = len(wash_hh & meas_hh)
    dq["eligibility_base_note"] = (
        "Adoption denominators use households active in BOTH windows: a household "
        "that never shops in the measurement window cannot adopt, and including it "
        "would understate adoption."
    )

    clean.to_parquet(config.CLEAN_TX, index=False)
    (config.DATA_PROCESSED / "dq_report.json").write_text(json.dumps(dq, indent=2, default=str))

    print(f"[clean] raw rows            {dq['raw_transaction_rows']:,}")
    print(f"[clean] unmatched products  {dq['rows_without_product_match']:,}")
    print(f"[clean] excluded            {dq['pct_rows_excluded']}% of rows, "
          f"{dq['pct_spend_excluded']}% of spend")
    print(f"[clean] analysis rows       {dq['analysis_rows']:,}")
    print(f"[clean] analysis households {dq['analysis_households']:,}")
    print(f"[clean] analysis categories {dq['analysis_categories']:,}")
    print(f"[clean] wrote {config.CLEAN_TX.name} and dq_report.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
