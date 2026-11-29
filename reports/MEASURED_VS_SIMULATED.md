# Measured vs Simulated — Project 2

Separates numbers computed from the transaction data from numbers that are chosen,
modelled, or generated. Read this before quoting anything from the repository.

---

## 1. Measured from the dataset

Computed by `src/pipeline.py` from The Complete Journey (2,469 households, Jan 2017 – Jan 2018).

| Figure | Value | Source file |
|---|---|---|
| Raw transaction lines | 1,469,307 | `dq_report.json` |
| Households | 2,467 with analysable lines (2,469 in file) | `dq_report.json` |
| Lines excluded (fuel, till adjustments, gift cards, no category) | 1.33% of rows | `dq_report.json` |
| Spend excluded | 8.99% of spend | `dq_report.json` |
| Fuel rows excluded (max quantity 89,638) | 12,997 | `dq_report.json` |
| Categories analysed | 300 | `category_penetration.csv` |
| Median category penetration | 24.81% | `pipeline_results.json` |
| Categories above 80% penetration | 7 | `pipeline_results.json` |
| Categories below 20% penetration | 133 | `pipeline_results.json` |
| Adoption base (active in both windows) | 2,240 households | `pipeline_results.json` |
| Median category adoption rate | 18.24% | `category_adoption.csv` |
| Category adoption events | 105,611 | `pipeline_results.json` |
| Category-brand pairs measured (after concentration guard) | 1,520 | `brand_adoption.csv` |
| Categories passing brand-analysis gates | 207 of 300 | `brand_analysable_categories.csv` |
| Median brand adoption rate | 9.59% | `brand_adoption.csv` |
| Brand adoption events | 275,710 | `pipeline_results.json` |
| Category repeat, Kaplan-Meier, by 30 / 90 days | 17.11% / 36.15% | `pipeline_results.json` |
| Brand repeat, Kaplan-Meier, by 30 / 90 days | 11.43% / 23.72% | `pipeline_results.json` |
| Censoring bias on 90-day category rate (median) | +3.5 pp | `pipeline_results.json` |
| Switching categories / habit categories | 20 / 95 | `brand_repertoire.csv` |
| Single-category baskets | 17.46% | `pipeline_results.json` |
| Category rules (lift, min 200 baskets) | 2,150 | `category_rules.csv` |
| Campaigns / targeted households / redemption households | 27 / 1,559 / 410 | `pipeline_results.json` |
| Pre-period balance metrics balanced | 0 of 4 | `campaign_pre_period_balance.csv` |
| Coupon-assisted vs other first purchases, 90-day repeat | 21.61% vs 24.51% | `coupon_assisted_adoption.csv` |

---

## 2. Chosen parameters (not measured)

| Parameter | Value | Why it is a choice |
|---|---|---|
| Washout and measurement windows | Weeks 1–13 / 14–53 | Design decision, justified in `config.py` |
| Concentration gate | Top brand proxy < 70% of lines | Threshold chosen; sensitivity not tested |
| Minimum brands / buyers / buyers per brand | 3 / 100 / 30 | Conventional floors, not optimised |
| Basket rule thresholds | support ≥ 1%, confidence ≥ 10%, lift ≥ 1.2, pair baskets ≥ 200 | Chosen floors |
| Experiment MDE | 15% relative | Business assumption, not estimated |
| Synthetic funnel stage conversions | 42% / 28% / 64% / 81% | **Chosen inputs** — see §3 |

---

## 3. Simulated — generated, not observed

| Output | What it actually is |
|---|---|
| Synthetic funnel (480,000 sessions) | Generated sessions. Only the purchase anchor is real. Every upstream stage and every stage conversion rate is a chosen parameter. |
| Experiment sample sizes | Arithmetic on measured baselines and the chosen 15% MDE. Describe what a test would need, not what it would find. |
| Opportunity scores (`category_opportunity`, `brand_opportunity`) | Prioritisation scores: headroom × observed spend × observed repeat. Assume a non-adopter behaves like an observed adopter. |

---

## 4. Observed but not causally attributed

| Pattern | Why it is not a conclusion |
|---|---|
| Campaign-targeted households spend about 4× more (mean $1,802 vs $453 in measurement window)* | Targeting was not random. Pre-period balance fails on all 4 metrics. The gap measures who was chosen, not what the campaign did. |
| Coupon-assisted first purchases repeat less than others | Self-selected. Not evidence coupons reduce repeat. |
| Cheese and deli meats co-occur at lift 9.3 | Association. Could be shared occasion, shared shopper or shelf adjacency. |
| Hot dogs → buns at 70% confidence, buns → hot dogs at 13% | Direction of association, not of cause. Justifies which way to point a recommendation, which is then tested. |

\* Currency is US dollars, as recorded in the source dataset.

---

## 5. Nothing in this project is

- an A/B test result,
- evidence that a campaign, coupon or recommendation changed behaviour,
- a forecast of revenue or adoption,
- a real customer funnel,
- a claim about any retailer other than the one whose shoppers the data records.
