"""
Market basket analysis at category level.

Support, confidence and lift for category pairs, computed over real baskets.

WHY CATEGORY LEVEL
------------------
There are 68,509 distinct products. Product-level pairs are almost all too
sparse to carry a stable lift, and a recommendation like "this exact SKU goes
with that exact SKU" is not what a category or growth team acts on. Categories
are the unit at which placement, mailers and recommendations are actually
decided.

WHAT LIFT DOES NOT MEAN
-----------------------
Lift(A,B) = P(A and B) / (P(A) x P(B)). It is a measure of co-occurrence
against independence, and it is symmetric. It says nothing about direction and
nothing about cause.

Three things routinely produce high lift with no causal link:
  * shared occasion - both bought for the same trip or event
  * shared shopper  - the same households buy both, for unrelated reasons
  * store layout    - adjacency already drives co-purchase

The only way to establish that placing A next to B increases B is to randomise
placement and measure it, which is what the experiment framework is for. These
rules are hypothesis generators.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config


def basket_category_matrix(tx: pd.DataFrame) -> pd.DataFrame:
    """One row per (basket, category) - the presence table rules are built from."""
    return (tx.groupby(["basket_id", "product_category"])
              .agg(lines=("household_id", "size"),
                   spend=("sales_value", "sum"),
                   household_id=("household_id", "first"))
              .reset_index())


def basket_profile(tx: pd.DataFrame) -> dict:
    """Shape of the basket base - the denominator for every support figure."""
    bc = basket_category_matrix(tx)
    per_basket = bc.groupby("basket_id").agg(
        categories=("product_category", "nunique"),
        spend=("spend", "sum"))
    return {
        "baskets": int(len(per_basket)),
        "single_category_baskets": int((per_basket.categories == 1).sum()),
        "single_category_pct": round(100 * float((per_basket.categories == 1).mean()), 2),
        "mean_categories_per_basket": round(float(per_basket.categories.mean()), 2),
        "median_categories_per_basket": float(per_basket.categories.median()),
        "mean_basket_spend": round(float(per_basket.spend.mean()), 2),
        "median_basket_spend": round(float(per_basket.spend.median()), 2),
        "note": "Single-category baskets cannot contribute to any pair rule; "
                "they stay in the denominator because support is defined over "
                "all baskets.",
    }


def category_rules(tx: pd.DataFrame,
                   min_support: float = config.MIN_SUPPORT,
                   min_confidence: float = config.MIN_CONFIDENCE,
                   min_lift: float = config.MIN_LIFT,
                   min_pair_baskets: int = config.MIN_PAIR_BASKETS,
                   top_categories: int = 120) -> pd.DataFrame:
    """
    Pairwise association rules A -> B over category co-occurrence in baskets.

    Both directions are emitted, because confidence is NOT symmetric: milk may
    appear in 60% of cereal baskets while cereal appears in 8% of milk baskets.
    That asymmetry is the actionable part - it tells you which way a
    recommendation should point.

    `min_pair_baskets` is an absolute floor on top of relative support. Lift is
    a ratio of small probabilities and becomes wildly unstable on thin cells;
    without a floor the top of the table fills with noise.
    """
    bc = basket_category_matrix(tx)
    n_baskets = bc.basket_id.nunique()

    keep = (bc.groupby("product_category")["basket_id"].nunique()
              .sort_values(ascending=False).head(top_categories).index)
    bc = bc[bc.product_category.isin(keep)]

    cats = sorted(bc.product_category.unique())
    idx = {c: i for i, c in enumerate(cats)}
    rows = bc.basket_id.astype("category")
    mat = np.zeros((rows.cat.categories.size, len(cats)), dtype=np.uint8)
    mat[rows.cat.codes.to_numpy(), bc.product_category.map(idx).to_numpy()] = 1

    counts = mat.sum(axis=0).astype(np.int64)                 # baskets per category
    co = (mat.T.astype(np.int32) @ mat.astype(np.int32)).astype(np.int64)  # pair counts

    support_single = counts / n_baskets
    out = []
    for i in range(len(cats)):
        for j in range(len(cats)):
            if i == j:
                continue
            pair = int(co[i, j])
            if pair < min_pair_baskets:
                continue
            sup = pair / n_baskets
            if sup < min_support:
                continue
            conf = pair / counts[i]
            if conf < min_confidence:
                continue
            lift = conf / support_single[j]
            if lift < min_lift:
                continue
            out.append({
                "antecedent": cats[i], "consequent": cats[j],
                "pair_baskets": pair,
                "support": sup,
                "antecedent_support": float(support_single[i]),
                "consequent_support": float(support_single[j]),
                "confidence": conf,
                "lift": lift,
                "leverage": sup - support_single[i] * support_single[j],
            })

    df = pd.DataFrame(out)
    if df.empty:
        return df
    # Conviction: how much more often A would occur without B than observed.
    df["conviction"] = np.where(
        df.confidence < 1,
        (1 - df.consequent_support) / (1 - df.confidence),
        np.inf)
    df["interpretation"] = (
        "association only - direction of confidence is actionable, lift is not causal")
    return df.sort_values("lift", ascending=False).reset_index(drop=True)


def asymmetry_pairs(rules: pd.DataFrame, top: int = 25) -> pd.DataFrame:
    """
    The pairs where confidence differs most by direction.

    These are the commercially useful ones: a strong A->B with a weak B->A says
    recommend B to A's buyers, and not the other way round.
    """
    if rules.empty:
        return rules
    r = rules.copy()
    r["pair_key"] = r.apply(
        lambda x: " | ".join(sorted([x.antecedent, x.consequent])), axis=1)
    both = r.groupby("pair_key").filter(lambda g: len(g) == 2)
    if both.empty:
        return pd.DataFrame()
    recs = []
    for key, g in both.groupby("pair_key"):
        g = g.sort_values("confidence", ascending=False)
        hi, lo = g.iloc[0], g.iloc[1]
        recs.append({
            "strong_direction": f"{hi.antecedent} -> {hi.consequent}",
            "strong_confidence": hi.confidence,
            "weak_direction": f"{lo.antecedent} -> {lo.consequent}",
            "weak_confidence": lo.confidence,
            "confidence_gap": hi.confidence - lo.confidence,
            "lift": hi.lift,
            "pair_baskets": int(hi.pair_baskets),
            "recommendation": f"recommend {hi.consequent} to {hi.antecedent} buyers",
        })
    return (pd.DataFrame(recs)
            .sort_values("confidence_gap", ascending=False)
            .head(top).reset_index(drop=True))


def cross_sell_candidates(rules: pd.DataFrame, adopt: pd.DataFrame,
                          top: int = 25) -> pd.DataFrame:
    """
    Join association rules to category headroom.

    A rule is only useful for growth if the consequent still has households left
    to win. A high-lift rule pointing at a category everyone already buys is
    interesting and worthless.
    """
    if rules.empty or adopt.empty:
        return pd.DataFrame()
    head = adopt[["product_category", "eligible_households", "new_adopters",
                  "adoption_rate_pct", "spend_per_adopter"]].copy()
    head["headroom_households"] = head.eligible_households - head.new_adopters
    df = rules.merge(head, left_on="consequent", right_on="product_category", how="inner")
    df["priority_score"] = df.lift * df.confidence * df.headroom_households
    cols = ["antecedent", "consequent", "pair_baskets", "support", "confidence",
            "lift", "headroom_households", "spend_per_adopter", "priority_score"]
    return (df.sort_values("priority_score", ascending=False)
              .head(top)[cols].reset_index(drop=True))
