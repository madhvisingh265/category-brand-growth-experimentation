"""
Brand penetration, new-to-brand adoption and switching behaviour.

WHAT 'BRAND' MEANS HERE
-----------------------
The dataset's `brand` column holds only 'National' or 'Private'. That is a tier
flag, not a brand name, and it cannot support brand-level analysis.

`manufacturer_id` is an anonymised manufacturer identifier (6,471 distinct
values). Within a product category, its distinct values behave as distinct
competing brands, so it is used as a BRAND PROXY throughout and is always
labelled as one.

Two honest caveats:
  * One manufacturer can own several real brands, so this under-counts variety.
  * The identifiers are anonymised, so a brand cannot be named - it can only be
    tracked. That is sufficient for penetration, adoption and switching, and
    insufficient for anything requiring brand identity.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config
from src.analytics.penetration import household_bases


def analysable_categories(tx: pd.DataFrame) -> pd.DataFrame:
    """
    Categories that can genuinely support brand analysis.

    Three gates, and the third matters most.

      1. at least MIN_BRANDS_PER_CATEGORY distinct brand proxies
      2. at least MIN_HOUSEHOLDS_PER_CATEGORY buying households
      3. NOT dominated by a single brand proxy

    Gate 3 exists because of a real artefact in this data. Some categories are
    served almost entirely by one manufacturer code - BOTTLE DEPOSITS and
    DISPOSIBLE FOILWARE are 100% one code, EGGS 93%, CORN 96%. Sixty of the 300
    categories are above 70%. In those, "adopting the brand" is arithmetically
    the same event as "adopting the category", and a brand adoption rate of
    100% is not a finding - it is the category rate wearing a different label.

    Two manufacturer codes drive most of this and are worth naming:
      * code 69  - the retailer's own private label: 12,676 products across 205
                   categories, every one tier 'Private'. A real single brand,
                   legitimately spanning the store.
      * code 2   - unbranded fresh produce (STONE FRUIT, MELONS, GRAPES,
                   POTATOES). Not a brand at all, just an absence of one.

    Both stay in the data; the concentration gate stops conclusions being drawn
    where the brand dimension is degenerate.
    """
    lines = tx.groupby(["product_category", "brand_id"]).size().rename("lines").reset_index()
    total = lines.groupby("product_category")["lines"].transform("sum")
    lines["share"] = lines.lines / total
    dominance = (lines.groupby("product_category")["share"].max()
                      .rename("top_brand_line_share").reset_index())

    g = (tx.groupby("product_category")
           .agg(brands=("brand_id", "nunique"),
                buyers=("household_id", "nunique"),
                spend=("sales_value", "sum"))
           .reset_index()
           .merge(dominance, on="product_category", how="left"))

    g["enough_brands"] = g.brands >= config.MIN_BRANDS_PER_CATEGORY
    g["enough_buyers"] = g.buyers >= config.MIN_HOUSEHOLDS_PER_CATEGORY
    g["brand_differentiated"] = g.top_brand_line_share < config.MAX_TOP_BRAND_SHARE
    g["analysable"] = g.enough_brands & g.enough_buyers & g.brand_differentiated
    g["excluded_reason"] = np.where(
        g.analysable, "",
        np.where(~g.enough_buyers, "too few buying households",
                 np.where(~g.enough_brands, "too few distinct brands",
                          "single brand dominates - brand adoption would "
                          "restate category adoption")))
    return g.sort_values("spend", ascending=False).reset_index(drop=True)


def brand_penetration(tx: pd.DataFrame) -> pd.DataFrame:
    """
    Per (category, brand proxy).

    THE DENOMINATOR IS THE POINT. Brand penetration is computed among
    **households that bought the category**, not among all households.

    Dividing by all households conflates two different failures - 'people do not
    buy this category' and 'people buy the category but not this brand'. Only
    the second is a brand problem, and only the second is addressable by brand
    marketing.
    """
    cat_buyers = tx.groupby("product_category")["household_id"].nunique().rename("category_buyers")
    cat_spend = tx.groupby("product_category")["sales_value"].sum().rename("category_spend")

    g = (tx.groupby(["product_category", "brand_id"])
           .agg(buyers=("household_id", "nunique"),
                baskets=("basket_id", "nunique"),
                spend=("sales_value", "sum"),
                brand_tier=("brand_tier", "first"))
           .reset_index()
           .merge(cat_buyers, on="product_category")
           .merge(cat_spend, on="product_category"))

    g["penetration_among_category_buyers_pct"] = 100 * g.buyers / g.category_buyers
    g["value_share_pct"] = 100 * g.spend / g.category_spend
    g["spend_per_buyer"] = g.spend / g.buyers
    g["reportable"] = g.buyers >= config.MIN_BUYERS_PER_BRAND
    g["denominator_definition"] = "households that bought the category"
    return g.sort_values(["product_category", "spend"], ascending=[True, False]).reset_index(drop=True)


def brand_adoption(tx: pd.DataFrame,
                   window: int = config.HEADLINE_REPEAT_WINDOW_DAYS) -> pd.DataFrame:
    """
    New-to-brand: a household that buys the category but had not bought this
    brand during the washout, and then does so in the measurement window.

    eligible      = households active in both windows that bought the CATEGORY
                    at some point, minus households that bought THIS BRAND in
                    the washout
    new_adopters  = eligible households whose first observed purchase of this
                    brand falls in the measurement window
    adoption_rate = new_adopters / eligible

    This is the metric the role's 'New-to-Brand Retailer Acquisition' objective
    describes: existing category buyers who have not yet tried a given brand.
    """
    bases = household_bases(tx)
    base = bases["adoption_base"]
    from src.analytics.repeat_behaviour import adoption_events   # avoids import cycle
    ev_all = adoption_events(tx, "brand")
    ev_idx = {k: g for k, g in ev_all.groupby(["product_category", "brand_id"])} if len(ev_all) else {}
    wash = tx[tx.in_washout]
    meas = tx[tx.in_measurement & tx.household_id.isin(base)]

    cat_ok = set(analysable_categories(tx).query("analysable").product_category)
    wash_brand = wash.groupby(["product_category", "brand_id"])["household_id"].apply(set)
    # Category buyers across the whole year, restricted to the adoption base.
    cat_buyers_all = (tx[tx.household_id.isin(base)]
                      .groupby("product_category")["household_id"].apply(set))

    rows = []
    for (cat, brand), grp in meas.groupby(["product_category", "brand_id"]):
        if cat not in cat_ok:
            continue
        eligible = cat_buyers_all.get(cat, set()) - wash_brand.get((cat, brand), set())
        if len(eligible) < config.MIN_BUYERS_PER_BRAND:
            continue
        adopters = set(grp.household_id.unique()) & eligible
        if len(adopters) < config.MIN_BUYERS_PER_BRAND:
            continue
        a = grp[grp.household_id.isin(adopters)]
        per_hh = a.groupby("household_id").agg(spend=("sales_value", "sum"))
        ev = ev_idx.get((cat, brand))
        if ev is None:
            continue
        at_risk = ev[ev.days_observed >= window]
        repeated_w = int((at_risk.days_to_repeat <= window).sum())
        rows.append({
            "product_category": cat,
            "brand_id": brand,
            "eligible_category_buyers": len(eligible),
            "new_brand_adopters": len(adopters),
            "brand_adoption_rate_pct": 100 * len(adopters) / len(eligible),
            "adopters_at_risk": int(len(at_risk)),
            "adopters_repeating": repeated_w,
            "post_adoption_repeat_pct": (100 * repeated_w / len(at_risk)) if len(at_risk) else float("nan"),
            "post_adoption_repeat_naive_pct": 100 * float(ev.repeated.mean()),
            "spend_per_adopter": float(per_hh.spend.mean()),
            "coupon_assisted_adopters": int(
                a.groupby("household_id")["has_coupon"].max().sum()),
        })

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["coupon_assisted_pct"] = 100 * out.coupon_assisted_adopters / out.new_brand_adopters
    out["window_days"] = window
    out["denominator_definition"] = (
        "category buyers in the adoption base who had not bought this brand "
        "during the washout")
    return out.sort_values("new_brand_adopters", ascending=False).reset_index(drop=True)


def brand_repertoire(tx: pd.DataFrame) -> pd.DataFrame:
    """
    Multi-brand behaviour per category: how many brands a typical household buys,
    and how concentrated their category spend is on one brand.

    loyalty_share = share of a household's category spend going to its single
                    largest brand, averaged across households.

    High repertoire + low loyalty share = a switching category, where a trial
    incentive is plausible. Low repertoire + high loyalty share = a habit
    category, where switching is expensive and defending share matters more.
    """
    cat_ok = set(analysable_categories(tx).query("analysable").product_category)
    sub = tx[tx.product_category.isin(cat_ok)]

    hb = (sub.groupby(["product_category", "household_id", "brand_id"])["sales_value"]
             .sum().reset_index())
    tot = hb.groupby(["product_category", "household_id"])["sales_value"].transform("sum")
    hb["share"] = np.where(tot > 0, hb.sales_value / tot, 0.0)

    per_hh = (hb.groupby(["product_category", "household_id"])
                .agg(brands_bought=("brand_id", "nunique"),
                     top_brand_share=("share", "max"))
                .reset_index())

    out = (per_hh.groupby("product_category")
                 .agg(households=("household_id", "nunique"),
                      mean_brands_per_household=("brands_bought", "mean"),
                      median_brands_per_household=("brands_bought", "median"),
                      pct_multibrand=("brands_bought", lambda s: 100 * float((s > 1).mean())),
                      mean_loyalty_share=("top_brand_share", "mean"))
                 .reset_index())

    out["behaviour"] = np.where(
        (out.pct_multibrand >= 50) & (out.mean_loyalty_share < 0.7),
        "switching category - trial incentives plausible",
        np.where(out.mean_loyalty_share >= 0.85,
                 "habit category - defend share, switching is expensive",
                 "mixed"))
    return out.sort_values("households", ascending=False).reset_index(drop=True)


def brand_opportunity(adopt: pd.DataFrame, pen: pd.DataFrame,
                      rep: pd.DataFrame) -> pd.DataFrame:
    """
    Rank (category, brand) pairs for a new-to-brand push.

    Wants: a large untried base, evidence the brand converts triers into
    repeaters, and a category where switching actually happens.

    Again a prioritisation score, not a forecast.
    """
    df = adopt.merge(
        pen[["product_category", "brand_id", "penetration_among_category_buyers_pct",
             "value_share_pct", "brand_tier"]],
        on=["product_category", "brand_id"], how="left")
    df = df.merge(rep[["product_category", "pct_multibrand", "mean_loyalty_share",
                       "behaviour"]], on="product_category", how="left")

    df["untried_households"] = df.eligible_category_buyers - df.new_brand_adopters
    df["switchability"] = (df.pct_multibrand.fillna(0) / 100).clip(0.05, 1.0)
    df["opportunity_value"] = (df.untried_households
                               * df.spend_per_adopter
                               * (df.post_adoption_repeat_pct.fillna(0) / 100).clip(lower=0.05)
                               * df.switchability)
    df["basis"] = "prioritisation score, not a forecast"
    return df.sort_values("opportunity_value", ascending=False).reset_index(drop=True)
