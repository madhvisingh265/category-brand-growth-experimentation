"""
================================================================================
SYNTHETIC DATA. NOT REAL CUSTOMER BEHAVIOUR.
================================================================================

The Complete Journey is a TRANSACTION dataset. It records what was bought. It
contains no product views, no add-to-cart events, no sessions and no browsing
of any kind.

A discovery -> view -> cart -> checkout -> purchase funnel therefore cannot be
measured from it. Rather than silently fabricate those events and present the
result as a finding, this module generates an explicitly synthetic event log so
that funnel *methodology* can be demonstrated, and keeps it quarantined:

  * every row carries is_synthetic = True
  * every output file is prefixed `synthetic_`
  * the dashboard page renders a warning banner above every chart
  * no figure from this module appears in any business finding

WHAT IS REAL AND WHAT IS NOT
----------------------------
REAL      the purchase anchor - which household bought which category in which
          week. Those events come from the transaction file unchanged.
SYNTHETIC every upstream stage, every session that did not convert, and every
          stage-to-stage conversion rate.

The conversion rates below are CHOSEN PARAMETERS, loosely set to resemble
published e-commerce norms. They are inputs, not measurements. Any funnel
percentage produced here is a consequence of these constants and tells you
nothing about this retailer or any other.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SYNTHETIC_WARNING = (
    "SYNTHETIC DATA - these events were generated, not observed. The source "
    "dataset contains transactions only, with no view or cart events. Stage "
    "conversion rates are chosen parameters. Nothing here is evidence about "
    "real customer behaviour."
)

# Chosen parameters. Not measured. Not fitted to anything.
STAGE_PARAMS = {
    "discovery_to_view": 0.42,
    "view_to_cart": 0.28,
    "cart_to_checkout": 0.64,
    "checkout_to_purchase": 0.81,
}

# Extra non-converting sessions generated per real purchase, so the funnel has
# a realistic top. Also a chosen parameter.
BROWSE_MULTIPLIER = 3.0

STAGES = ["discovery", "view", "cart", "checkout", "purchase"]


def generate_events(tx: pd.DataFrame, seed: int = 20260101,
                    max_anchors: int = 120_000) -> pd.DataFrame:
    """
    Build a synthetic session-level event log anchored on real purchases.

    Each real (household, category, basket) purchase becomes a session that
    reached `purchase`. Additional non-converting sessions are generated around
    it, each dropping out at a stage drawn from STAGE_PARAMS.

    Returns one row per session with the furthest stage reached.
    """
    rng = np.random.default_rng(seed)

    anchors = (tx.groupby(["household_id", "basket_id", "product_category"])
                 .agg(date=("transaction_date", "min"),
                      week=("week", "min"),
                      spend=("sales_value", "sum"))
                 .reset_index())
    if len(anchors) > max_anchors:
        anchors = anchors.sample(max_anchors, random_state=seed).reset_index(drop=True)

    n_conv = len(anchors)
    converted = pd.DataFrame({
        "household_id": anchors.household_id.to_numpy(),
        "product_category": anchors.product_category.to_numpy(),
        "date": anchors.date.to_numpy(),
        "week": anchors.week.to_numpy(),
        "spend": anchors.spend.to_numpy(),
        "furthest_stage": "purchase",
        "converted": True,
        "anchor": "real purchase (stage 'purchase' only)",
    })

    # Non-converting sessions, sampled from the same household/category mix.
    n_extra = int(n_conv * BROWSE_MULTIPLIER)
    pick = rng.integers(0, n_conv, size=n_extra)
    p = STAGE_PARAMS
    # Probability of dropping at each stage, conditional on not converting.
    drop_probs = np.array([
        1 - p["discovery_to_view"],
        p["discovery_to_view"] * (1 - p["view_to_cart"]),
        p["discovery_to_view"] * p["view_to_cart"] * (1 - p["cart_to_checkout"]),
        p["discovery_to_view"] * p["view_to_cart"] * p["cart_to_checkout"]
        * (1 - p["checkout_to_purchase"]),
    ])
    drop_probs = drop_probs / drop_probs.sum()
    drop_stage = rng.choice(STAGES[:4], size=n_extra, p=drop_probs)

    not_converted = pd.DataFrame({
        "household_id": anchors.household_id.to_numpy()[pick],
        "product_category": anchors.product_category.to_numpy()[pick],
        "date": anchors.date.to_numpy()[pick],
        "week": anchors.week.to_numpy()[pick],
        "spend": 0.0,
        "furthest_stage": drop_stage,
        "converted": False,
        "anchor": "fully synthetic session",
    })

    ev = pd.concat([converted, not_converted], ignore_index=True)
    ev["session_id"] = np.arange(len(ev))
    ev["is_synthetic"] = True
    ev["WARNING"] = "SYNTHETIC - generated, not observed"
    return ev.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def funnel_summary(ev: pd.DataFrame) -> pd.DataFrame:
    """Stage counts and stage-to-stage conversion for the synthetic funnel."""
    rank = {s: i for i, s in enumerate(STAGES)}
    reached = ev.furthest_stage.map(rank)
    rows = []
    prev = None
    for i, stage in enumerate(STAGES):
        n = int((reached >= i).sum())
        rows.append({
            "stage": stage,
            "sessions_reaching": n,
            "pct_of_top": 100 * n / len(ev),
            "step_conversion_pct": (100 * n / prev) if prev else 100.0,
            "drop_off": (prev - n) if prev else 0,
            "is_synthetic": True,
        })
        prev = n
    out = pd.DataFrame(rows)
    out["WARNING"] = SYNTHETIC_WARNING
    return out


def funnel_by_category(ev: pd.DataFrame, top: int = 20) -> pd.DataFrame:
    """Synthetic funnel split by category, for the largest categories."""
    rank = {s: i for i, s in enumerate(STAGES)}
    e = ev.copy()
    e["rank"] = e.furthest_stage.map(rank)
    big = e.product_category.value_counts().head(top).index
    e = e[e.product_category.isin(big)]
    rows = []
    for cat, g in e.groupby("product_category"):
        rec = {"product_category": cat, "sessions": int(len(g))}
        for i, stage in enumerate(STAGES):
            rec[f"{stage}_pct"] = 100 * float((g["rank"] >= i).mean())
        rec["cart_abandonment_pct"] = (
            100 * (1 - float((g["rank"] >= rank["checkout"]).sum())
                   / max(1, int((g["rank"] >= rank["cart"]).sum()))))
        rows.append(rec)
    out = pd.DataFrame(rows).sort_values("sessions", ascending=False).reset_index(drop=True)
    out["is_synthetic"] = True
    return out


def biggest_drop_offs(summary: pd.DataFrame) -> pd.DataFrame:
    """
    Where the synthetic funnel leaks most.

    Demonstrates the method a real funnel analysis would use: rank steps by
    absolute sessions lost, not by percentage, because a small percentage drop
    at a wide stage loses more customers than a large one at a narrow stage.
    """
    s = summary[summary.drop_off > 0].copy()
    s["lost_sessions"] = s.drop_off
    s["step"] = s.stage.apply(
        lambda x: f"{STAGES[STAGES.index(x)-1]} -> {x}")
    out = s[["step", "lost_sessions", "step_conversion_pct"]].sort_values(
        "lost_sessions", ascending=False).reset_index(drop=True)
    out["is_synthetic"] = True
    out["WARNING"] = SYNTHETIC_WARNING
    return out


def parameters_record() -> dict:
    """The chosen parameters, recorded so outputs are reproducible and auditable."""
    return {
        "status": "SYNTHETIC - chosen parameters, not measured",
        "stage_conversion_parameters": STAGE_PARAMS,
        "browse_multiplier": BROWSE_MULTIPLIER,
        "stages": STAGES,
        "real_component": "purchase anchor (household, category, basket, week)",
        "synthetic_component": "all upstream stages and all non-converting sessions",
        "warning": SYNTHETIC_WARNING,
    }
