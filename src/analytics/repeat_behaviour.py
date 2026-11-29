"""
Purchase-to-repeat behaviour after a first observed purchase.

THE CENSORING PROBLEM
---------------------
The observation window ends on 2018-01-01. A household that first buys a
category in week 50 has ~14 days left to repeat; one that first buys in week 20
has ~230. Computing "repeat within 90 days" across both groups silently mixes
households that COULD repeat with households that ran out of time, and always
biases the rate downwards.

Two corrections are applied, and both are reported:

  1. RESTRICTED RATE (the headline). For a W-day window, only households with at
     least W days of remaining observation are counted. The denominator becomes
     'households that could have repeated', which is the only denominator that
     means anything.

  2. KAPLAN-MEIER. A survival estimate using every adopter, treating households
     with insufficient follow-up as right-censored rather than discarding them.
     This uses the partial information in a household observed for 45 days.

The naive rate is computed too - not to be used, but so the size of the bias is
visible rather than assumed away.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config
from src.analytics.penetration import household_bases


# ---------------------------------------------------------------------------
# Adoption events
# ---------------------------------------------------------------------------
def adoption_events(tx: pd.DataFrame, level: str = "category") -> pd.DataFrame:
    """
    One row per (household, unit) first observed purchase in the measurement
    window, where `unit` is a category or a (category, brand) pair.

    Returns first_date, next_date (first repeat purchase of the same unit after
    first_date), days_to_repeat and days_observed.
    """
    if level not in {"category", "brand"}:
        raise ValueError("level must be 'category' or 'brand'")

    bases = household_bases(tx)
    base = bases["adoption_base"]
    keys = ["product_category"] if level == "category" else ["product_category", "brand_id"]

    wash = tx[tx.in_washout]
    prior = wash.groupby(keys + ["household_id"]).size().reset_index()[keys + ["household_id"]]
    prior["_prior"] = True

    meas = tx[tx.in_measurement & tx.household_id.isin(base)]
    meas = meas.merge(prior, on=keys + ["household_id"], how="left")
    meas = meas[meas._prior.isna()].drop(columns="_prior")
    if meas.empty:
        return pd.DataFrame()

    # Basket-level: a repeat means a *separate shopping trip*, not another line
    # in the same basket.
    trips = (meas.groupby(keys + ["household_id", "basket_id"])
                 .agg(date=("transaction_date", "min"),
                      spend=("sales_value", "sum"),
                      coupon=("has_coupon", "max"))
                 .reset_index())
    trips = trips.sort_values(keys + ["household_id", "date"])

    g = trips.groupby(keys + ["household_id"], sort=False)
    first = g.agg(first_date=("date", "min"),
                  trips=("basket_id", "nunique"),
                  total_spend=("spend", "sum"),
                  first_coupon=("coupon", "first")).reset_index()

    # A repeat is a trip on a LATER DAY. A household that fills two baskets in
    # the same store visit has not "repeated" - counting that would record a
    # repeat at zero elapsed days and inflate every short-window rate.
    later = trips.merge(first[keys + ["household_id", "first_date"]],
                        on=keys + ["household_id"], how="left")
    later = later[later.date > later.first_date]
    second = (later.groupby(keys + ["household_id"])["date"].min()
                   .rename("second_date").reset_index())

    ev = first.merge(second, on=keys + ["household_id"], how="left")
    end = tx.transaction_date.max()
    ev["days_observed"] = (end - ev.first_date).dt.days
    ev["days_to_repeat"] = (ev.second_date - ev.first_date).dt.days
    ev["repeated"] = ev.second_date.notna()
    ev["level"] = level
    return ev


# ---------------------------------------------------------------------------
# Repeat rates
# ---------------------------------------------------------------------------
def repeat_rates(ev: pd.DataFrame, keys: list[str],
                 windows=config.REPEAT_WINDOWS_DAYS,
                 min_at_risk: int = 30) -> pd.DataFrame:
    """Restricted and naive repeat rates side by side, per window."""
    if ev.empty:
        return pd.DataFrame()
    rows = []
    for key_vals, grp in ev.groupby(keys, sort=False):
        if not isinstance(key_vals, tuple):
            key_vals = (key_vals,)
        rec = dict(zip(keys, key_vals))
        rec["adopters"] = int(len(grp))
        rec["median_days_observed"] = float(grp.days_observed.median())
        keep = False
        for w in windows:
            at_risk = grp[grp.days_observed >= w]
            rep_restricted = (at_risk.days_to_repeat <= w).sum()
            rep_naive = (grp.days_to_repeat <= w).sum()
            rec[f"at_risk_{w}d"] = int(len(at_risk))
            rec[f"repeat_{w}d_pct"] = (
                100 * float(rep_restricted) / len(at_risk) if len(at_risk) else np.nan)
            rec[f"repeat_{w}d_naive_pct"] = 100 * float(rep_naive) / len(grp)
            rec[f"censored_out_{w}d"] = int(len(grp) - len(at_risk))
            if len(at_risk) >= min_at_risk:
                keep = True
        if keep:
            rows.append(rec)
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return out.sort_values("adopters", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Kaplan-Meier
# ---------------------------------------------------------------------------
def kaplan_meier(ev: pd.DataFrame, horizon: int = 180) -> pd.DataFrame:
    """
    Kaplan-Meier estimate of the probability of having repeated by day t.

    Event   = a second purchase of the same unit, at days_to_repeat.
    Censored= no repeat observed; the household contributes until days_observed.

    S(t) = product over event times t_i <= t of (1 - d_i / n_i), where n_i is the
    number still at risk just before t_i and d_i the repeats at t_i.
    Reported as 1 - S(t): cumulative probability of repeat.
    """
    if ev.empty:
        return pd.DataFrame()
    time = np.where(ev.repeated, ev.days_to_repeat, ev.days_observed).astype(float)
    event = ev.repeated.to_numpy().astype(bool)
    time = np.clip(time, 0, None)

    order = np.argsort(time, kind="mergesort")
    time, event = time[order], event[order]

    n = len(time)
    rows, surv, at_risk = [], 1.0, n
    for t in np.unique(time):
        mask = time == t
        d = int(event[mask].sum())
        c = int((~event[mask]).sum())
        if at_risk <= 0:
            break
        if d > 0:
            surv *= (1 - d / at_risk)
        rows.append({"day": float(t), "at_risk": at_risk, "repeats": d,
                     "censored": c, "cum_repeat_prob": 1 - surv})
        at_risk -= (d + c)

    km = pd.DataFrame(rows)
    return km[km.day <= horizon].reset_index(drop=True)


def km_milestones(km: pd.DataFrame, windows=config.REPEAT_WINDOWS_DAYS) -> dict:
    """Cumulative repeat probability at each window, read off the KM curve."""
    if km.empty:
        return {}
    out = {}
    for w in windows:
        upto = km[km.day <= w]
        out[f"km_repeat_by_{w}d_pct"] = (
            round(100 * float(upto.cum_repeat_prob.iloc[-1]), 2) if len(upto) else None)
    out["km_median_days_to_repeat"] = _km_median(km)
    return out


def _km_median(km: pd.DataFrame):
    hit = km[km.cum_repeat_prob >= 0.5]
    return float(hit.day.iloc[0]) if len(hit) else None


def censoring_summary(ev: pd.DataFrame,
                      windows=config.REPEAT_WINDOWS_DAYS) -> dict:
    """How much data each restricted window throws away, and why."""
    if ev.empty:
        return {}
    out = {"adopters": int(len(ev)),
           "median_days_observed": float(ev.days_observed.median()),
           "observed_repeat_pct_any_time": round(100 * float(ev.repeated.mean()), 2)}
    for w in windows:
        at_risk = int((ev.days_observed >= w).sum())
        out[f"at_risk_{w}d"] = at_risk
        out[f"excluded_from_{w}d_window"] = int(len(ev) - at_risk)
        out[f"pct_excluded_{w}d"] = round(100 * (1 - at_risk / len(ev)), 2)
    return out
