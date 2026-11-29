"""
Growth experimentation framework: power analysis, sample sizing and three
fully specified experiment designs.

Baselines are NOT invented. Every baseline rate below is read from the measured
outputs of this pipeline, so each design is sized against the behaviour actually
observed in the data.

Nothing here has been run. These are designs with pre-committed success criteria
- which is the point: committing to the decision rule before seeing the result
is what stops an experiment being rationalised after the fact.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

import numpy as np
from scipy import stats

from src import config


# ---------------------------------------------------------------------------
# Power and sample size
# ---------------------------------------------------------------------------
def sample_size_two_proportions(p_control: float, mde_relative: float,
                                alpha: float = config.DEFAULT_ALPHA,
                                power: float = config.DEFAULT_POWER,
                                two_sided: bool = True) -> dict:
    """
    Sample size PER ARM for detecting a relative lift on a conversion rate.

        n = (z_{1-a/2} + z_{1-b})^2 * (p1(1-p1) + p2(1-p2)) / (p2 - p1)^2

    `mde_relative` is a RELATIVE lift: 0.10 means "detect a 10% improvement on
    the baseline rate", so a 4.0% baseline becomes 4.4%. Relative is used
    because that is how stakeholders describe targets; the absolute difference
    it implies is returned too, since that is what actually drives the maths.
    """
    if not 0 < p_control < 1:
        raise ValueError("p_control must be strictly between 0 and 1")
    if mde_relative <= 0:
        raise ValueError("mde_relative must be positive")

    p1 = p_control
    p2 = p_control * (1 + mde_relative)
    if p2 >= 1:
        raise ValueError(
            f"baseline {p1:.4f} with +{mde_relative:.0%} exceeds 100%")

    z_a = stats.norm.ppf(1 - alpha / 2) if two_sided else stats.norm.ppf(1 - alpha)
    z_b = stats.norm.ppf(power)
    delta = p2 - p1
    n = ((z_a + z_b) ** 2) * (p1 * (1 - p1) + p2 * (1 - p2)) / (delta ** 2)
    n = int(math.ceil(n))
    return {
        "baseline_rate": round(p1, 5),
        "target_rate": round(p2, 5),
        "absolute_lift_pp": round(100 * delta, 4),
        "relative_lift_pct": round(100 * mde_relative, 2),
        "alpha": alpha, "power": power, "two_sided": two_sided,
        "n_per_arm": n, "n_total": 2 * n,
        "test": "two-proportion z-test",
    }


def sample_size_two_means(sd: float, mde_absolute: float,
                          alpha: float = config.DEFAULT_ALPHA,
                          power: float = config.DEFAULT_POWER) -> dict:
    """
    Sample size per arm for a difference in means (e.g. basket value).

        n = 2 * (z_{1-a/2} + z_{1-b})^2 * sd^2 / delta^2

    Spend distributions are right-skewed, so the normal approximation is
    optimistic. The returned dict says so, and recommends a trimmed or
    log-transformed primary metric.
    """
    if sd <= 0 or mde_absolute <= 0:
        raise ValueError("sd and mde_absolute must be positive")
    z_a = stats.norm.ppf(1 - alpha / 2)
    z_b = stats.norm.ppf(power)
    n = int(math.ceil(2 * ((z_a + z_b) ** 2) * (sd ** 2) / (mde_absolute ** 2)))
    return {
        "sd": round(sd, 4), "mde_absolute": round(mde_absolute, 4),
        "alpha": alpha, "power": power,
        "n_per_arm": n, "n_total": 2 * n,
        "test": "two-sample t-test (Welch)",
        "caveat": "spend is right-skewed; the normal approximation understates "
                  "the required n. Prefer a trimmed mean or log transform, or "
                  "bootstrap the interval.",
    }


def minimum_detectable_effect(p_control: float, n_per_arm: int,
                              alpha: float = config.DEFAULT_ALPHA,
                              power: float = config.DEFAULT_POWER) -> dict:
    """
    Invert the calculation: given the pool you actually have, what is the
    smallest lift you could detect?

    This is the question that prevents wasted experiments. If the honest answer
    is "we could only detect a 40% improvement", the experiment should not run.
    """
    z_a = stats.norm.ppf(1 - alpha / 2)
    z_b = stats.norm.ppf(power)
    p = p_control
    # Solve approximately, assuming variance at the control rate.
    delta = (z_a + z_b) * math.sqrt(2 * p * (1 - p) / n_per_arm)
    return {
        "baseline_rate": round(p, 5),
        "n_per_arm": n_per_arm,
        "mde_absolute_pp": round(100 * delta, 4),
        "mde_relative_pct": round(100 * delta / p, 2),
        "detectable_target_rate": round(p + delta, 5),
    }


def duration_weeks(n_total_required: int, eligible_pool: int,
                   weekly_reach_rate: float = 1.0,
                   min_weeks: int = 4) -> dict:
    """
    How long the experiment must run.

    `min_weeks` has a purpose beyond sample size: purchase cycles for most
    grocery categories run 2-4 weeks, so a shorter test measures novelty rather
    than behaviour change, and cannot observe a repeat purchase at all.
    """
    if eligible_pool <= 0:
        return {"feasible": False, "reason": "no eligible households"}
    reachable_per_week = max(1.0, eligible_pool * weekly_reach_rate)
    weeks_for_n = n_total_required / reachable_per_week
    weeks = max(min_weeks, int(math.ceil(weeks_for_n)))
    return {
        "feasible": n_total_required <= eligible_pool,
        "eligible_pool": eligible_pool,
        "n_total_required": n_total_required,
        "pool_utilisation_pct": round(100 * n_total_required / eligible_pool, 1),
        "recommended_weeks": weeks,
        "min_weeks_rationale": (
            f"floor of {min_weeks} weeks: grocery purchase cycles run 2-4 weeks, "
            "so a shorter test cannot observe a repeat purchase"),
    }


# ---------------------------------------------------------------------------
# Experiment designs
# ---------------------------------------------------------------------------
@dataclass
class ExperimentDesign:
    code: str
    name: str
    business_objective: str
    hypothesis: str
    target_audience: str
    eligibility_criteria: list[str]
    control_group: str
    treatment_group: str
    primary_kpi: str
    primary_kpi_definition: str
    secondary_kpis: list[str]
    guardrail_metrics: list[str]
    statistical_test: str
    randomisation_unit: str
    success_criteria: str
    stopping_criteria: list[str]
    threats_to_validity: list[str]
    baseline: dict = field(default_factory=dict)
    sizing: dict = field(default_factory=dict)
    duration: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def build_designs(baselines: dict,
                  mde_relative: float = 0.15,
                  alpha: float = config.DEFAULT_ALPHA,
                  power: float = config.DEFAULT_POWER) -> list[ExperimentDesign]:
    """
    Three designs, sized against measured baselines.

    `baselines` must supply:
      category_adoption_rate, category_eligible_pool, category_name
      brand_adoption_rate,    brand_eligible_pool,    brand_label
      cross_sell_rate,        cross_sell_pool,        cross_sell_pair
      basket_spend_sd,        basket_spend_mean
    """
    designs: list[ExperimentDesign] = []

    # ------------------------------------------------ A: category discovery
    p_a = baselines["category_adoption_rate"]
    size_a = sample_size_two_proportions(p_a, mde_relative, alpha, power)
    designs.append(ExperimentDesign(
        code="A",
        name="Category discovery through placement and visibility",
        business_objective=(
            "Increase the number of households making a first purchase in a "
            "target category."),
        hypothesis=(
            f"Giving {baselines['category_name']} prominent placement and a "
            "dedicated slot in the weekly mailer increases first-time category "
            "purchases among eligible households, versus no added visibility."),
        target_audience=(
            "Active shoppers who have never purchased the target category in the "
            "observation window."),
        eligibility_criteria=[
            "Shopped at least once in each of the last 4 weeks (genuinely active)",
            "Zero purchases in the target category during the 13-week look-back",
            "Not enrolled in another live category experiment",
            "Consented to marketing contact where the treatment uses a channel",
        ],
        control_group="No added visibility; standard store layout and mailer.",
        treatment_group=(
            "End-cap placement plus a dedicated mailer slot for the target "
            "category, for the full test duration."),
        primary_kpi="First-time category purchase rate",
        primary_kpi_definition=(
            "Households making >=1 purchase in the target category during the "
            "test window, divided by eligible households randomised into that "
            "arm. Denominator is fixed at randomisation and never recomputed."),
        secondary_kpis=[
            "Repeat category purchase within 30 days of first purchase",
            "Category spend per adopting household",
            "Units per category basket",
            "Share of adopters buying the category more than once",
        ],
        guardrail_metrics=[
            "Total basket value (the category must not simply cannibalise)",
            "Spend in adjacent substitute categories",
            "Gross margin per basket after promotional cost",
            "Mailer opt-out rate",
        ],
        statistical_test=(
            "Two-proportion z-test on the primary KPI; chi-square as a check. "
            "Difference-in-differences against the look-back window if "
            "randomisation is imperfect."),
        randomisation_unit=(
            "Household. Store-level randomisation would confound with store "
            "demographics and catchment."),
        success_criteria=(
            f"First-time category purchase rate in treatment exceeds control by "
            f">={100*mde_relative:.0f}% relative, significant at alpha={alpha}, "
            "with no guardrail breach. Pre-committed before launch."),
        stopping_criteria=[
            "Fixed horizon; no peeking. Interim looks inflate false positives "
            "unless an alpha-spending function is agreed in advance.",
            "Stop early only for a guardrail breach: total basket value down "
            ">2% in treatment, or margin per basket down >5%.",
            "Stop if a data-quality fault makes arm assignment unreliable.",
        ],
        threats_to_validity=[
            "Seasonality: category demand is seasonal, so both arms must run "
            "concurrently - never treatment-now against control-last-quarter.",
            "Spillover: households in the same store see the end-cap regardless "
            "of arm, diluting the measured effect towards zero.",
            "Novelty: a visibility lift can decay once the display stops.",
            "Left-censoring: 'never purchased' is observed, not absolute.",
        ],
        baseline={"measured_adoption_rate_pct": round(100 * p_a, 2),
                  "category": baselines["category_name"],
                  "eligible_pool": baselines["category_eligible_pool"],
                  "source": "measured in category_adoption.csv"},
        sizing=size_a,
        duration=duration_weeks(size_a["n_total"], baselines["category_eligible_pool"]),
    ))

    # ------------------------------------------------ B: first-time brand adoption
    p_b = baselines["brand_adoption_rate"]
    size_b = sample_size_two_proportions(p_b, mde_relative, alpha, power)
    designs.append(ExperimentDesign(
        code="B",
        name="First-time brand adoption via introductory incentive",
        business_objective=(
            "Convert existing category buyers into first-time buyers of a "
            "specific brand, and retain them beyond the incentive."),
        hypothesis=(
            f"A targeted introductory offer on {baselines['brand_label']} "
            "increases first-time brand purchase among category buyers who have "
            "not bought that brand, versus no offer."),
        target_audience=(
            "Households that buy the category regularly but have never bought "
            "the target brand in the observation window."),
        eligibility_criteria=[
            ">=2 purchases in the target category during the look-back window",
            "Zero purchases of the target brand in the look-back window",
            "Active in the last 4 weeks",
            "Reachable on the offer channel",
        ],
        control_group="No brand-specific offer; ordinary category promotions only.",
        treatment_group="Targeted introductory discount on the brand's core SKU.",
        primary_kpi="First-time brand purchase rate",
        primary_kpi_definition=(
            "Households making >=1 purchase of the target brand during the test "
            "window, divided by eligible households randomised into that arm."),
        secondary_kpis=[
            "Repeat brand purchase within 60 days at FULL price",
            "Brand share of the household's category spend after adoption",
            "Incremental category spend",
            "Share of adopters who buy the brand a third time",
        ],
        guardrail_metrics=[
            "Category margin after discount - the decisive guardrail",
            "Cannibalisation of the household's previous brand within the category",
            "Total category spend (the offer must not just shift share down-value)",
            "Return rate on the promoted SKU",
        ],
        statistical_test=(
            "Two-proportion z-test on first purchase. Repeat-at-full-price is "
            "analysed with a survival model to handle households adopting late "
            "in the window."),
        randomisation_unit="Household.",
        success_criteria=(
            f"First-purchase rate up >={100*mde_relative:.0f}% relative "
            f"(alpha={alpha}), AND repeat-at-full-price within 60 days not worse "
            "than the organic adopter rate, AND category margin guardrail intact. "
            "A first-purchase win with no repeat is a discount, not adoption."),
        stopping_criteria=[
            "Fixed horizon of at least 8 weeks: a 60-day repeat window cannot "
            "be observed in less.",
            "Stop for margin breach: category margin down >5% in treatment.",
            "Stop if redemption concentrates in <10% of treated households, "
            "which indicates a targeting fault rather than an effect.",
        ],
        threats_to_validity=[
            "Discount-seeking selection: redeemers are the most deal-sensitive "
            "households and the least likely to repeat at full price. This is "
            "why the repeat KPI is specified at full price.",
            "Forward-buying: households stockpile, inflating the test window and "
            "depressing the following one. Measure a post-period too.",
            "Brand proxy: brands are anonymised manufacturer identifiers, so a "
            "real deployment must map the proxy to an actual brand first.",
        ],
        baseline={"measured_brand_adoption_rate_pct": round(100 * p_b, 2),
                  "brand": baselines["brand_label"],
                  "eligible_pool": baselines["brand_eligible_pool"],
                  "source": "measured in brand_adoption.csv"},
        sizing=size_b,
        duration=duration_weeks(size_b["n_total"], baselines["brand_eligible_pool"],
                                min_weeks=8),
    ))

    # ------------------------------------------------ C: complementary recommendations
    p_c = baselines["cross_sell_rate"]
    size_c = sample_size_two_proportions(p_c, mde_relative, alpha, power)
    size_c_spend = sample_size_two_means(
        baselines["basket_spend_sd"], 0.03 * baselines["basket_spend_mean"])
    designs.append(ExperimentDesign(
        code="C",
        name="Complementary product recommendations",
        business_objective=(
            "Increase cross-category purchasing and basket size using observed "
            "complementary relationships."),
        hypothesis=(
            f"Recommending the complement in the pair {baselines['cross_sell_pair']} "
            "at the point of decision increases purchase of the recommended "
            "category and basket value, versus no recommendation."),
        target_audience=(
            "Households buying the antecedent category who do not currently buy "
            "the consequent category."),
        eligibility_criteria=[
            ">=1 purchase of the antecedent category in the look-back window",
            "Zero purchases of the consequent category in the look-back window",
            "Active in the last 4 weeks",
        ],
        control_group="No recommendation; standard experience.",
        treatment_group=(
            "Complementary category surfaced at the point of decision - shelf "
            "talker, basket-page module or receipt offer."),
        primary_kpi="Attach rate of the recommended category",
        primary_kpi_definition=(
            "Households purchasing the consequent category within the test "
            "window, divided by eligible households in that arm."),
        secondary_kpis=[
            "Basket value among households buying the antecedent",
            "Categories per basket",
            "Repeat purchase of the recommended category within 30 days",
        ],
        guardrail_metrics=[
            "Substitution away from other categories - the main failure mode",
            "Total basket margin",
            "Recommendation dismissal or opt-out rate",
            "Checkout friction where the recommendation is digital",
        ],
        statistical_test=(
            "Two-proportion z-test on attach rate. Basket value compared with "
            "Welch's t-test on trimmed means, or Mann-Whitney, because spend is "
            "right-skewed."),
        randomisation_unit=(
            "Household, held constant across sessions so a shopper does not see "
            "both experiences."),
        success_criteria=(
            f"Attach rate up >={100*mde_relative:.0f}% relative (alpha={alpha}) "
            "AND total basket value not reduced. A rise in the recommended "
            "category funded entirely by a fall elsewhere is not growth."),
        stopping_criteria=[
            "Fixed horizon of at least 4 weeks to cover a full purchase cycle.",
            "Stop if total basket value falls >2% in treatment.",
            "Stop if dismissal rate exceeds 40%, indicating poor relevance.",
        ],
        threats_to_validity=[
            "The association is not causal: the pair was identified from "
            "co-occurrence, which shared occasion, shared shopper or existing "
            "store adjacency can produce without any complementarity.",
            "Cannibalisation is the likeliest failure and is why the guardrail "
            "is total basket value, not category sales.",
            "Position effects: a recommendation can win simply by occupying a "
            "better slot than whatever it displaced.",
        ],
        baseline={"measured_attach_rate_pct": round(100 * p_c, 2),
                  "pair": baselines["cross_sell_pair"],
                  "eligible_pool": baselines["cross_sell_pool"],
                  "basket_spend_mean": baselines["basket_spend_mean"],
                  "source": "measured in category_rules.csv / category_adoption.csv"},
        sizing={"primary_attach_rate": size_c, "secondary_basket_value": size_c_spend},
        duration=duration_weeks(size_c["n_total"], baselines["cross_sell_pool"]),
    ))

    return designs


def analyse_two_proportions(x_control: int, n_control: int,
                            x_treatment: int, n_treatment: int,
                            alpha: float = config.DEFAULT_ALPHA) -> dict:
    """
    Readout for a completed two-proportion test, with a confidence interval on
    the difference.

    Provided so the planner is usable end to end. It analyses numbers the user
    supplies; it does not analyse any experiment in this repository, because
    none has been run.
    """
    p1 = x_control / n_control
    p2 = x_treatment / n_treatment
    p_pool = (x_control + x_treatment) / (n_control + n_treatment)
    se_pool = math.sqrt(p_pool * (1 - p_pool) * (1 / n_control + 1 / n_treatment))
    z = (p2 - p1) / se_pool if se_pool else 0.0
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))
    se_unpool = math.sqrt(p1 * (1 - p1) / n_control + p2 * (1 - p2) / n_treatment)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    diff = p2 - p1
    return {
        "control_rate": round(p1, 5), "treatment_rate": round(p2, 5),
        "absolute_difference_pp": round(100 * diff, 4),
        "relative_lift_pct": round(100 * diff / p1, 2) if p1 else None,
        "z_statistic": round(z, 4), "p_value": round(float(p_value), 6),
        "significant": bool(p_value < alpha), "alpha": alpha,
        "ci_lower_pp": round(100 * (diff - z_crit * se_unpool), 4),
        "ci_upper_pp": round(100 * (diff + z_crit * se_unpool), 4),
        "note": "statistical significance is not commercial significance - "
                "check the effect against the guardrails and the cost to serve",
    }
