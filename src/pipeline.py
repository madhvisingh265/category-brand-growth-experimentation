"""
End-to-end analytical pipeline.

    python -m src.pipeline            full run
    python -m src.pipeline --skip-clean   reuse the cleaned parquet

Stages
  1. clean       raw parquet -> analysis table + data-quality report
  2. warehouse   analysis table -> DuckDB model + 10 business queries
  3. analytics   penetration, brands, repeat, basket, promotions, experiments
  4. synthetic   clearly-labelled synthetic funnel, written to separate files
  5. outputs     CSVs in data/processed/, headline figures in pipeline_results.json

Every number written here is computed from the dataset, with two labelled
exceptions: the experiment SIZING (arithmetic on measured baselines plus a
chosen MDE) and the SYNTHETIC FUNNEL (generated events). Both are recorded in
reports/MEASURED_VS_SIMULATED.md.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import pandas as pd

from src import clean as clean_mod
from src import config, warehouse
from src.analytics import (basket, brands, experiments, penetration,
                           promotions, repeat_behaviour, synthetic_funnel)

OUT = config.DATA_PROCESSED


def _save(df: pd.DataFrame, name: str) -> None:
    path = OUT / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"[pipeline]   -> {path.name} ({len(df):,} rows)")


def main(skip_clean: bool = False) -> int:
    t0 = datetime.now(timezone.utc)
    OUT.mkdir(parents=True, exist_ok=True)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------ stage 1
    if not skip_clean or not config.CLEAN_TX.exists():
        print("\n=== STAGE 1: CLEAN ===")
        clean_mod.main()
    else:
        print("\n=== STAGE 1: CLEAN (skipped, parquet present) ===")

    tx = pd.read_parquet(config.CLEAN_TX)
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])

    # ------------------------------------------------ stage 2
    print("\n=== STAGE 2: WAREHOUSE ===")
    con = warehouse.connect()
    warehouse.build(con)
    print()
    warehouse.run_all(con)
    con.close()

    results: dict = {"generated_utc": t0.isoformat(timespec="seconds")}
    dq = json.loads((OUT / "dq_report.json").read_text())

    # ------------------------------------------------ stage 3a: penetration
    print("\n=== STAGE 3a: CATEGORY PENETRATION & ADOPTION ===")
    bases = penetration.household_bases(tx)
    pen = penetration.category_penetration(tx)
    _save(pen, "category_penetration")
    adopt = penetration.category_adoption(tx)
    _save(adopt, "category_adoption")
    cat_rep = penetration.category_repeat_after_adoption(tx)
    _save(cat_rep, "category_repeat")
    opp = penetration.penetration_opportunity(pen, adopt, cat_rep)
    _save(opp, "category_opportunity")

    results["bases"] = {
        "all_households": len(bases["all_households"]),
        "washout_households": len(bases["washout_households"]),
        "measurement_households": len(bases["measurement_households"]),
        "adoption_base": len(bases["adoption_base"]),
        "washout_weeks": list(config.WASHOUT_WEEKS),
        "measurement_weeks": list(config.MEASUREMENT_WEEKS),
    }
    results["category_penetration"] = {
        "categories": int(len(pen)),
        "median_penetration_pct": round(float(pen.penetration_pct.median()), 2),
        "categories_above_80pct": int((pen.penetration_pct >= 80).sum()),
        "categories_below_20pct": int((pen.penetration_pct < 20).sum()),
        "top_by_spend": pen.head(5)[
            ["product_category", "penetration_pct", "spend"]].round(2).to_dict("records"),
    }
    results["category_adoption"] = {
        "categories_measured": int(len(adopt)),
        "median_adoption_rate_pct": round(float(adopt.adoption_rate_pct.median()), 2),
        "total_new_adoption_events": int(adopt.new_adopters.sum()),
        "top_by_adopters": adopt.head(5)[
            ["product_category", "eligible_households", "new_adopters",
             "adoption_rate_pct"]].round(2).to_dict("records"),
    }
    results["top_category_opportunities"] = opp.head(8)[
        ["product_category", "headroom_households", "adoption_rate_pct",
         "repeat_rate_pct", "spend_per_adopter", "opportunity_value"]
    ].round(2).to_dict("records")
    results["left_censoring_note"] = penetration.LEFT_CENSORING_NOTE
    print(f"[pipeline] categories {len(pen)}, median penetration "
          f"{results['category_penetration']['median_penetration_pct']}%")

    # ------------------------------------------------ stage 3b: brands
    print("\n=== STAGE 3b: BRAND PENETRATION & ADOPTION ===")
    cat_ok = brands.analysable_categories(tx)
    _save(cat_ok, "brand_analysable_categories")
    bpen = brands.brand_penetration(tx)
    _save(bpen, "brand_penetration")
    badopt = brands.brand_adoption(tx)
    _save(badopt, "brand_adoption")
    rep = brands.brand_repertoire(tx)
    _save(rep, "brand_repertoire")
    bopp = brands.brand_opportunity(badopt, bpen, rep)
    _save(bopp, "brand_opportunity")

    results["brand_proxy"] = {
        "brand_column_values": dq["brand_column_values"],
        "brand_column_is_tier_not_name": True,
        "proxy_used": "manufacturer_id within product_category",
        "distinct_manufacturer_ids": dq["distinct_manufacturer_ids"],
        "categories_supporting_brand_analysis": int(cat_ok.analysable.sum()),
        "median_brands_per_category": dq["median_brands_per_category"],
        "caveat": "manufacturer is not brand: one manufacturer may own several "
                  "brands, so brand variety is under-counted. Identifiers are "
                  "anonymised, so brands can be tracked but not named.",
    }
    results["brand_adoption"] = {
        "category_brand_pairs_measured": int(len(badopt)),
        "median_brand_adoption_rate_pct": round(float(badopt.brand_adoption_rate_pct.median()), 2),
        "median_post_adoption_repeat_pct": round(float(badopt.post_adoption_repeat_pct.median()), 2),
        "median_coupon_assisted_pct": round(float(badopt.coupon_assisted_pct.median()), 2),
        "top_by_adopters": badopt.head(5)[
            ["product_category", "brand_id", "eligible_category_buyers",
             "new_brand_adopters", "brand_adoption_rate_pct",
             "post_adoption_repeat_pct"]].round(2).to_dict("records"),
    }
    switch = rep[rep.behaviour.str.startswith("switching")]
    habit = rep[rep.behaviour.str.startswith("habit")]
    results["repertoire"] = {
        "categories_profiled": int(len(rep)),
        "switching_categories": int(len(switch)),
        "habit_categories": int(len(habit)),
        "median_pct_multibrand": round(float(rep.pct_multibrand.median()), 2),
        "median_loyalty_share": round(float(rep.mean_loyalty_share.median()), 4),
    }
    print(f"[pipeline] brand pairs {len(badopt)}, switching categories {len(switch)}, "
          f"habit categories {len(habit)}")

    # ------------------------------------------------ stage 3c: repeat
    print("\n=== STAGE 3c: PURCHASE-TO-REPEAT ===")
    ev_cat = repeat_behaviour.adoption_events(tx, "category")
    rr_cat = repeat_behaviour.repeat_rates(ev_cat, ["product_category"])
    _save(rr_cat, "repeat_rates_category")
    km_cat = repeat_behaviour.kaplan_meier(ev_cat)
    _save(km_cat, "km_curve_category")

    ev_brand = repeat_behaviour.adoption_events(tx, "brand")
    rr_brand = repeat_behaviour.repeat_rates(ev_brand, ["product_category", "brand_id"])
    _save(rr_brand, "repeat_rates_brand")
    km_brand = repeat_behaviour.kaplan_meier(ev_brand)
    _save(km_brand, "km_curve_brand")

    results["repeat_behaviour"] = {
        "category_level": {
            **repeat_behaviour.censoring_summary(ev_cat),
            **repeat_behaviour.km_milestones(km_cat),
        },
        "brand_level": {
            **repeat_behaviour.censoring_summary(ev_brand),
            **repeat_behaviour.km_milestones(km_brand),
        },
    }
    # The bias the restricted denominator removes, quantified.
    if not rr_cat.empty:
        results["repeat_behaviour"]["censoring_bias_90d_pp"] = round(float(
            (rr_cat.repeat_90d_pct - rr_cat.repeat_90d_naive_pct).median()), 2)
    print(f"[pipeline] category adoption events {len(ev_cat):,}, "
          f"brand adoption events {len(ev_brand):,}")

    # ------------------------------------------------ stage 3d: basket
    print("\n=== STAGE 3d: MARKET BASKET ===")
    prof = basket.basket_profile(tx)
    results["basket_profile"] = prof
    rules = basket.category_rules(tx)
    _save(rules, "category_rules")
    asym = basket.asymmetry_pairs(rules)
    _save(asym, "rule_asymmetry")
    xs = basket.cross_sell_candidates(rules, adopt)
    _save(xs, "cross_sell_candidates")
    results["market_basket"] = {
        "rules_found": int(len(rules)),
        "max_lift": round(float(rules.lift.max()), 3) if len(rules) else None,
        "median_lift": round(float(rules.lift.median()), 3) if len(rules) else None,
        "top_rules": rules.head(5)[
            ["antecedent", "consequent", "pair_baskets", "support",
             "confidence", "lift"]].round(4).to_dict("records") if len(rules) else [],
        "causal_caveat": "association only; shared occasion, shared shopper and "
                         "store adjacency all produce lift without complementarity",
    }
    print(f"[pipeline] rules {len(rules)}, "
          f"single-category baskets {prof['single_category_pct']}%")

    # ------------------------------------------------ stage 3e: promotions
    print("\n=== STAGE 3e: COUPONS & CAMPAIGNS ===")
    results["coupon_usage"] = promotions.coupon_usage_summary(tx)
    results["campaign_overview"] = promotions.campaign_overview()
    bal = promotions.pre_period_balance(tx)
    _save(bal, "campaign_pre_period_balance")
    contrast = promotions.campaign_exposure_contrast(tx)
    _save(contrast, "campaign_exposure_contrast")
    ca = promotions.coupon_assisted_adoption(ev_brand)
    _save(ca, "coupon_assisted_adoption")
    results["pre_period_balance"] = {
        "metrics_tested": int(len(bal)),
        "metrics_balanced": int(bal.balanced.sum()),
        "max_abs_standardised_diff": round(float(bal.standardised_diff.abs().max()), 3),
        "detail": bal.to_dict("records"),
        "verdict": ("campaign groups are NOT balanced before treatment; a naive "
                    "post-period comparison is confounded"
                    if not bal.balanced.all() else
                    "groups appear balanced on tested metrics"),
    }
    results["selection_bias_note"] = promotions.SELECTION_BIAS_NOTE
    print(f"[pipeline] pre-period balance: {bal.balanced.sum()}/{len(bal)} metrics balanced")

    # ------------------------------------------------ stage 3f: experiments
    print("\n=== STAGE 3f: EXPERIMENT DESIGNS ===")
    top_cat = opp.iloc[0]
    top_brand = bopp.iloc[0]
    top_rule = xs.iloc[0] if len(xs) else rules.iloc[0]
    per_basket = tx.groupby("basket_id")["sales_value"].sum()

    baselines = {
        "category_adoption_rate": float(top_cat.adoption_rate_pct) / 100,
        "category_eligible_pool": int(top_cat.eligible_households),
        "category_name": str(top_cat.product_category),
        "brand_adoption_rate": float(top_brand.brand_adoption_rate_pct) / 100,
        "brand_eligible_pool": int(top_brand.eligible_category_buyers),
        "brand_label": f"{top_brand.product_category} / brand {int(top_brand.brand_id)}",
        "cross_sell_rate": float(top_rule.confidence) if "confidence" in top_rule else 0.1,
        "cross_sell_pool": int(top_rule.headroom_households) if "headroom_households" in top_rule else 500,
        "cross_sell_pair": f"{top_rule.antecedent} -> {top_rule.consequent}",
        "basket_spend_sd": float(per_basket.std()),
        "basket_spend_mean": float(per_basket.mean()),
    }
    designs = [d.to_dict() for d in experiments.build_designs(baselines)]
    (OUT / "experiment_designs.json").write_text(json.dumps(designs, indent=2, default=str))
    print(f"[pipeline]   -> experiment_designs.json ({len(designs)} designs)")

    results["experiment_baselines"] = {k: (round(v, 4) if isinstance(v, float) else v)
                                       for k, v in baselines.items()}
    results["experiment_feasibility"] = []
    for d in designs:
        sizing = d["sizing"]
        s = sizing.get("primary_attach_rate", sizing)
        dur = d["duration"]
        mde_now = experiments.minimum_detectable_effect(
            s["baseline_rate"], max(1, dur["eligible_pool"] // 2))
        results["experiment_feasibility"].append({
            "code": d["code"], "name": d["name"],
            "baseline_rate_pct": round(100 * s["baseline_rate"], 2),
            "n_per_arm_for_15pct_lift": s["n_per_arm"],
            "eligible_pool": dur["eligible_pool"],
            "feasible_in_this_dataset": dur["feasible"],
            "mde_with_available_pool_relative_pct": mde_now["mde_relative_pct"],
        })
    feasible = sum(1 for f in results["experiment_feasibility"]
                   if f["feasible_in_this_dataset"])
    print(f"[pipeline] designs feasible with this panel: {feasible}/{len(designs)}")

    # ------------------------------------------------ stage 4: synthetic funnel
    print("\n=== STAGE 4: SYNTHETIC FUNNEL (labelled, quarantined) ===")
    sev = synthetic_funnel.generate_events(tx)
    fsum = synthetic_funnel.funnel_summary(sev)
    _save(fsum, "synthetic_funnel_summary")
    _save(synthetic_funnel.funnel_by_category(sev), "synthetic_funnel_by_category")
    _save(synthetic_funnel.biggest_drop_offs(fsum), "synthetic_funnel_dropoffs")
    results["synthetic_funnel"] = {
        **synthetic_funnel.parameters_record(),
        "sessions_generated": int(len(sev)),
        "stage_counts": fsum[["stage", "sessions_reaching"]].to_dict("records"),
    }
    print(f"[pipeline] generated {len(sev):,} SYNTHETIC sessions "
          "(not real behaviour)")

    # ------------------------------------------------ headline
    results["headline"] = {
        "raw_transaction_rows": dq["raw_transaction_rows"],
        "analysis_rows": dq["analysis_rows"],
        "households": dq["analysis_households"],
        "baskets": dq["analysis_baskets"],
        "categories": dq["analysis_categories"],
        "analysis_spend": dq["analysis_spend"],
        "pct_rows_excluded": dq["pct_rows_excluded"],
        "pct_spend_excluded": dq["pct_spend_excluded"],
        "adoption_base_households": len(bases["adoption_base"]),
        "coupon_households_pct": results["coupon_usage"]["households_using_coupons_pct"],
        "campaigns": results["campaign_overview"]["campaigns"],
        "households_targeted": results["campaign_overview"]["households_targeted"],
    }

    (OUT / "pipeline_results.json").write_text(json.dumps(results, indent=2, default=str))
    print(f"\n[pipeline] wrote {OUT / 'pipeline_results.json'}")
    dt = (datetime.now(timezone.utc) - t0).total_seconds()
    print(f"\n=== PIPELINE COMPLETE in {dt:.1f}s ===")
    return 0


if __name__ == "__main__":
    sys.exit(main(skip_clean="--skip-clean" in sys.argv))
