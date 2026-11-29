"""
Coupon and campaign analysis - and a demonstration of why the obvious version
of it is wrong.

WHAT THE DATA ACTUALLY CONTAINS
-------------------------------
Unusually for a public dataset, this one carries real marketing treatment
history: 27 campaigns delivered to 1,559 of 2,469 households, 981 distinct
coupons covering 41,857 products, and 2,102 redemptions. Transaction lines
carry `coupon_disc` (manufacturer) and `coupon_match_disc` (retailer match).

WHY THE OBVIOUS COMPARISON IS INVALID
-------------------------------------
"Coupon users repeat more than non-users, therefore coupons drive repeat" is a
selection effect, not a finding. Three mechanisms produce that gap with no
causal effect at all:

  * Targeting. Campaign households were SELECTED, not randomised. If the
    retailer targeted engaged shoppers, they would have repeated anyway.
  * Self-selection. Among targeted households, the ones who bother to redeem
    are the more engaged ones.
  * Reverse causation. Heavy category buyers encounter more of that category's
    coupons simply by shopping it more.

`pre_period_balance` below tests this empirically rather than asserting it: it
compares targeted and untargeted households on behaviour in the washout window,
BEFORE any campaign in this analysis ran. If the groups already differ there,
any later difference is contaminated - and that is exactly what is found.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config


def _load(name: str) -> pd.DataFrame:
    return pd.read_parquet(config.DATA_RAW / f"{name}.parquet")


def coupon_usage_summary(tx: pd.DataFrame) -> dict:
    """Overall coupon footprint in the analysis universe."""
    lines = int(tx.has_coupon.sum())
    hh = int(tx.loc[tx.has_coupon, "household_id"].nunique())
    baskets = int(tx.loc[tx.has_coupon, "basket_id"].nunique())
    return {
        "coupon_lines": lines,
        "coupon_lines_pct": round(100 * lines / len(tx), 2),
        "households_using_coupons": hh,
        "households_using_coupons_pct": round(100 * hh / tx.household_id.nunique(), 2),
        "baskets_with_coupon": baskets,
        "baskets_with_coupon_pct": round(100 * baskets / tx.basket_id.nunique(), 2),
        "manufacturer_coupon_value": round(float(tx.coupon_disc.sum()), 2),
        "retailer_match_value": round(float(tx.coupon_match_disc.sum()), 2),
        "retail_discount_value": round(float(tx.retail_disc.sum()), 2),
        "spend_on_coupon_lines": round(float(tx.loc[tx.has_coupon, "sales_value"].sum()), 2),
    }


def campaign_overview() -> dict:
    """Campaign reach and structure, from the campaign tables."""
    camp = _load("campaigns")
    desc = _load("campaign_descriptions")
    red = _load("coupon_redemptions")
    coup = _load("coupons")
    per_hh = camp.groupby("household_id").size()
    return {
        "campaigns": int(desc.campaign_id.nunique()),
        "campaign_types": desc.campaign_type.value_counts().to_dict(),
        "household_campaign_pairs": int(len(camp)),
        "households_targeted": int(camp.household_id.nunique()),
        "mean_campaigns_per_targeted_household": round(float(per_hh.mean()), 2),
        "max_campaigns_per_household": int(per_hh.max()),
        "distinct_coupons": int(coup.coupon_upc.nunique()),
        "products_covered_by_coupons": int(coup.product_id.nunique()),
        "redemptions": int(len(red)),
        "households_redeeming": int(red.household_id.nunique()),
        "redemption_rate_of_targeted_pct": round(
            100 * red.household_id.nunique() / camp.household_id.nunique(), 2),
    }


def pre_period_balance(tx: pd.DataFrame) -> pd.DataFrame:
    """
    THE CRITICAL CHECK.

    Compares campaign-targeted and untargeted households on WASHOUT-window
    behaviour - a period before the campaigns analysed here began. Randomised
    groups would be balanced. Any imbalance is evidence that targeting was
    selective, and therefore that a naive post-period comparison measures who
    was chosen rather than what the campaign did.
    """
    camp = _load("campaigns")
    targeted = set(camp.household_id.unique())
    wash = tx[tx.in_washout]

    per_hh = (wash.groupby("household_id")
                  .agg(spend=("sales_value", "sum"),
                       baskets=("basket_id", "nunique"),
                       categories=("product_category", "nunique"),
                       weeks=("week", "nunique"))
                  .reset_index())
    per_hh["group"] = np.where(per_hh.household_id.isin(targeted),
                               "campaign-targeted", "not targeted")

    rows = []
    for metric in ["spend", "baskets", "categories", "weeks"]:
        a = per_hh.loc[per_hh.group == "campaign-targeted", metric]
        b = per_hh.loc[per_hh.group == "not targeted", metric]
        pooled_sd = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        rows.append({
            "metric": metric,
            "targeted_mean": round(float(a.mean()), 2),
            "untargeted_mean": round(float(b.mean()), 2),
            "targeted_median": round(float(a.median()), 2),
            "untargeted_median": round(float(b.median()), 2),
            "difference_pct": round(100 * (a.mean() - b.mean()) / b.mean(), 1),
            "standardised_diff": round(
                float((a.mean() - b.mean()) / pooled_sd), 3) if pooled_sd else np.nan,
            "targeted_n": int(len(a)),
            "untargeted_n": int(len(b)),
        })
    out = pd.DataFrame(rows)
    # |SMD| > 0.1 is the usual threshold for meaningful imbalance.
    out["balanced"] = out.standardised_diff.abs() < 0.1
    return out


def coupon_assisted_adoption(ev: pd.DataFrame) -> pd.DataFrame:
    """
    Among first observed brand purchases, compare households whose FIRST
    purchase carried a coupon with those whose did not, on subsequent repeat.

    Reported as an observational contrast with its confound named. It is not an
    effect estimate and must not be read as one.
    """
    if ev.empty:
        return pd.DataFrame()
    e = ev.copy()
    e["first_purchase_group"] = np.where(e.first_coupon.astype(bool),
                                         "coupon-assisted first purchase",
                                         "no coupon on first purchase")
    rows = []
    for grp, g in e.groupby("first_purchase_group"):
        rec = {"group": grp, "adopters": int(len(g)),
               "median_days_observed": float(g.days_observed.median()),
               "mean_spend_after_adoption": round(float(g.total_spend.mean()), 2)}
        for w in config.REPEAT_WINDOWS_DAYS:
            at_risk = g[g.days_observed >= w]
            rec[f"at_risk_{w}d"] = int(len(at_risk))
            rec[f"repeat_{w}d_pct"] = (
                round(100 * float((at_risk.days_to_repeat <= w).mean()), 2)
                if len(at_risk) else np.nan)
        rows.append(rec)
    out = pd.DataFrame(rows)
    out["causal_claim"] = "none - groups are self-selected, not randomised"
    return out


def campaign_exposure_contrast(tx: pd.DataFrame) -> pd.DataFrame:
    """
    Measurement-window outcomes for targeted vs untargeted households, shown
    ONLY alongside the pre-period balance that invalidates reading it causally.

    Kept in the repository deliberately: the contrast is what a naive analysis
    would report, and showing it next to the imbalance is how the point is made.
    """
    camp = _load("campaigns")
    targeted = set(camp.household_id.unique())
    meas = tx[tx.in_measurement]

    per_hh = (meas.groupby("household_id")
                  .agg(spend=("sales_value", "sum"),
                       baskets=("basket_id", "nunique"),
                       categories=("product_category", "nunique"))
                  .reset_index())
    per_hh["group"] = np.where(per_hh.household_id.isin(targeted),
                               "campaign-targeted", "not targeted")

    out = (per_hh.groupby("group")
                 .agg(households=("household_id", "nunique"),
                      mean_spend=("spend", "mean"),
                      median_spend=("spend", "median"),
                      mean_baskets=("baskets", "mean"),
                      mean_categories=("categories", "mean"))
                 .round(2).reset_index())
    out["read_as"] = "association only; see pre_period_balance"
    return out


SELECTION_BIAS_NOTE = (
    "Campaign households were targeted, not randomised. The pre-period balance "
    "check compares the two groups on washout-window behaviour, before these "
    "campaigns ran, and finds them already different. Any measurement-window "
    "difference therefore mixes campaign effect with selection, and the two "
    "cannot be separated with this data. A randomised holdout - which the "
    "experiment framework specifies - is the only clean route to an effect size."
)
