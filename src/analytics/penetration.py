"""
Category penetration and new-to-category adoption.

Three denominators appear in this module and they are NOT interchangeable.
Every function states which one it uses, because quoting a penetration figure
without its denominator is the most common way these metrics mislead.

  D1  all households in the analysis universe            (2,467)
  D2  households active in BOTH washout and measurement  (the adoption base)
  D3  households that bought the category                (the base for repeat)
"""
from __future__ import annotations

import pandas as pd

from src import config


# ---------------------------------------------------------------------------
# Bases
# ---------------------------------------------------------------------------
def household_bases(tx: pd.DataFrame) -> dict:
    """The three denominators, computed once and reused."""
    wash = set(tx.loc[tx.in_washout, "household_id"].unique())
    meas = set(tx.loc[tx.in_measurement, "household_id"].unique())
    return {
        "all_households": set(tx.household_id.unique()),
        "washout_households": wash,
        "measurement_households": meas,
        "adoption_base": wash & meas,
    }


# ---------------------------------------------------------------------------
# Penetration (D1)
# ---------------------------------------------------------------------------
def category_penetration(tx: pd.DataFrame) -> pd.DataFrame:
    """
    Per category, over the whole observation year.

    penetration_pct = unique buying households / ALL analysis households (D1).

    This is 'what share of our shoppers ever touched this category', which is
    the number a category manager means by penetration.
    """
    n_all = tx.household_id.nunique()
    total_spend = float(tx.sales_value.sum())

    g = (tx.groupby("product_category")
           .agg(buyers=("household_id", "nunique"),
                baskets=("basket_id", "nunique"),
                lines=("household_id", "size"),
                spend=("sales_value", "sum"),
                brands=("brand_id", "nunique"))
           .reset_index())

    g["penetration_pct"] = 100 * g.buyers / n_all
    g["spend_share_pct"] = 100 * g.spend / total_spend
    g["spend_per_buyer"] = g.spend / g.buyers
    g["baskets_per_buyer"] = g.baskets / g.buyers
    g["denominator"] = n_all
    g["denominator_definition"] = "all households in analysis universe (D1)"
    return g.sort_values("spend", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# New-to-category adoption (D2)
# ---------------------------------------------------------------------------
def category_adoption(tx: pd.DataFrame) -> pd.DataFrame:
    """
    First OBSERVED category purchase in the measurement window, among households
    that were shopping in the washout window and did not buy the category there.

    eligible        = (active in washout AND active in measurement)
                      MINUS (bought this category during washout)
    new_adopters    = eligible households whose first category purchase falls in
                      the measurement window
    adoption_rate   = new_adopters / eligible                            (D2)

    The washout is what makes this defensible. Without it, every household's
    first purchase in the file would be called a 'first purchase', when for most
    categories it is simply a routine repeat that happens to be the first one
    visible. This still cannot see purchases made before 2017 - see
    `left_censoring_note`.
    """
    bases = household_bases(tx)
    base = bases["adoption_base"]

    wash = tx[tx.in_washout]
    meas = tx[tx.in_measurement & tx.household_id.isin(base)]

    prior = wash.groupby("product_category")["household_id"].apply(set)

    rows = []
    for cat, grp in meas.groupby("product_category"):
        prior_buyers = prior.get(cat, set())
        eligible = base - prior_buyers
        if len(eligible) < config.MIN_HOUSEHOLDS_PER_CATEGORY:
            continue
        adopters = set(grp.household_id.unique()) & eligible
        if not adopters:
            continue
        adopter_rows = grp[grp.household_id.isin(adopters)]
        rows.append({
            "product_category": cat,
            "prior_buyers_in_washout": len(prior_buyers),
            "eligible_households": len(eligible),
            "new_adopters": len(adopters),
            "adoption_rate_pct": 100 * len(adopters) / len(eligible),
            "adopter_spend": float(adopter_rows.sales_value.sum()),
            "spend_per_adopter": float(adopter_rows.sales_value.sum()) / len(adopters),
        })

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["denominator_definition"] = (
        "households active in washout AND measurement, excluding washout "
        "buyers of the category (D2)")
    return out.sort_values("new_adopters", ascending=False).reset_index(drop=True)


def category_repeat_after_adoption(tx: pd.DataFrame,
                                   window: int = config.HEADLINE_REPEAT_WINDOW_DAYS
                                   ) -> pd.DataFrame:
    """
    Of households that newly adopted a category, what share bought it again on a
    LATER DAY within `window` days, among households observed for at least
    `window` days after their first purchase?

    repeat_rate_pct = repeaters within window / adopters with >= window days observed  (D3)

    The restricted denominator removes right-censoring: a household whose first
    purchase falls in the last weeks of the year has not had `window` days to
    repeat, so counting it as a non-repeater would bias the rate downwards.
    A repeat must fall on a later day than the first purchase (same-day second
    baskets are not repeats). The naive any-time rate is returned alongside,
    for comparison only.
    """
    from src.analytics.repeat_behaviour import adoption_events   # avoids import cycle

    ev = adoption_events(tx, "category")
    if ev.empty:
        return pd.DataFrame()
    spend = ev.groupby("product_category").total_spend.mean().rename("spend_per_adopter")
    rows = []
    for cat, grp in ev.groupby("product_category"):
        if len(grp) < config.MIN_HOUSEHOLDS_PER_CATEGORY:
            continue
        at_risk = grp[grp.days_observed >= window]
        repeated_w = int((at_risk.days_to_repeat <= window).sum())
        rows.append({
            "product_category": cat,
            "adopters": int(len(grp)),
            "at_risk": int(len(at_risk)),
            "repeated": repeated_w,
            "repeat_rate_pct": (100 * repeated_w / len(at_risk)) if len(at_risk) else float("nan"),
            "repeat_rate_naive_pct": 100 * float(grp.repeated.mean()),
            "median_days_observed_after_first": float(grp.days_observed.median()),
            "spend_per_adopter": float(spend.loc[cat]),
        })
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["window_days"] = window
    out["denominator_definition"] = (
        f"new adopters with >= {window} days of observation after first purchase (D3)")
    return out.sort_values("adopters", ascending=False).reset_index(drop=True)


def penetration_opportunity(pen: pd.DataFrame, adopt: pd.DataFrame,
                            rep: pd.DataFrame) -> pd.DataFrame:
    """
    Rank categories by headroom: large non-buying base, demonstrated willingness
    to adopt, and demonstrated stickiness once adopted.

    headroom_households = eligible households that did NOT adopt
    opportunity_value   = headroom x observed spend per adopter x observed
                          repeat rate

    This is a PRIORITISATION SCORE, not a forecast. It assumes a non-adopter
    who could be converted would behave like an observed adopter, which is
    exactly the assumption an experiment exists to test.
    """
    df = (adopt.merge(pen[["product_category", "penetration_pct", "spend",
                           "spend_per_buyer", "brands"]],
                      on="product_category", how="left")
               .merge(rep[["product_category", "repeat_rate_pct"]],
                      on="product_category", how="left"))
    df["headroom_households"] = df.eligible_households - df.new_adopters
    df["repeat_rate_pct"] = df.repeat_rate_pct.fillna(0.0)
    df["opportunity_value"] = (df.headroom_households
                               * df.spend_per_adopter
                               * (df.repeat_rate_pct / 100).clip(lower=0.05))
    df["basis"] = "prioritisation score, not a forecast"
    return df.sort_values("opportunity_value", ascending=False).reset_index(drop=True)


LEFT_CENSORING_NOTE = (
    "The file covers one year only. A household's purchases before 2017-01-01 "
    "are unobserved, so 'first observed purchase' is not 'first ever purchase'. "
    "The 13-week washout removes the larger error - calling a routine repeat a "
    "first purchase - but a household that bought the category in 2016 and not "
    "in Q1 2017 will still be counted as an adopter. Adoption rates here are "
    "therefore upper bounds on true new-to-category behaviour."
)
