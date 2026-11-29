# Category & Brand Adoption Growth Experimentation Lab

A framework for finding where a grocery shopper base can grow by **adopting new categories and
brands**, testing whether that growth is real, and planning the experiments that would prove it.

Built on **The Complete Journey** (84.51° / dunnhumby): one year of whole-store transactions from
2,469 US households, January 2017 to January 2018, with coupon, campaign and promotion history.
Every measured figure here is computed from that data by the pipeline in `src/`. Experiment
designs are sized on measured baselines and **nothing has been run**. The one component that
generates data is a clearly labelled synthetic funnel, quarantined on its own page.

> **What this data is.** Households, not retailers. The methods transfer to a B2B retailer base.
> The numbers describe this grocer's shoppers only.

---

## What the analysis found

| Question | Answer from the data |
|---|---|
| Where is category headroom? | Median category penetration is **24.81%**; only 7 of 300 categories reach 80%. Largest prioritised headroom: infant formula, diapers, prepaid wireless. |
| Do brand trials stick? | Median brand adoption **9.59%**. Brand repeat by 90 days is **23.72%**, against **36.15%** for categories (Kaplan-Meier, censoring-adjusted). |
| Where does switching happen? | **20** of 207 profiled categories are switching categories. **95** are habit categories where loyalty share averages 0.86. |
| Which pairs are complementary? | Pasta sauce ↔ noodles (lift 9.87), deli meat ↔ cheese (9.33). Hot dog → buns is strongly one-directional: 70% vs 13%. |
| Is the campaign effect real? | **Cannot be claimed.** Targeted households were already different before any campaign ran (0 of 4 pre-period metrics balanced). |
| Which experiments can this panel power? | **One of three.** Cross-sell (Design C) is feasible. Category discovery and brand incentive need far larger samples than this panel holds. |

Full commentary: [`reports/BUSINESS_RECOMMENDATIONS.md`](reports/BUSINESS_RECOMMENDATIONS.md).

---

## The three methodological decisions that matter

**1. A washout window.** Weeks 1–13 are used only to observe what a household already buys.
Adoption is measured in weeks 14–53, among households active in both windows that did not buy
the category in the look-back. Without this, every household's first purchase in the file would
be called a "first purchase", when most are routine repeats that happen to be the first visible.

**2. Brand is a proxy, and some categories are excluded.** The `brand` column holds only
`National` or `Private`, a tier flag rather than a brand. Brands are proxied by
`manufacturer_id` within category. But 60 categories are over 70% one manufacturer, where
"adopting the brand" is the same event as adopting the category. A brand adoption rate of 100%
there is an artefact. The concentration gate flags all 60. Of those, 33 are excluded on that
ground alone and the other 27 also fail a sample-size gate. In total 207 of 300 categories pass
every gate, and the exclusions are reported.

**3. Right-censoring is corrected, not ignored.** The file ends on 1 January 2018. A household
that first buys in week 50 has two weeks to repeat. Repeat is reported both as a restricted rate
(only households with the full window) and as a Kaplan-Meier curve (partial follow-up used).
The naive rate understates 90-day repeat by a median **3.5 percentage points**.

---

## Dashboard

Six pages, Streamlit and Plotly.

| Page | Question it answers |
|---|---|
| Category Adoption Overview | Where are the penetration gaps, and which categories have headroom? |
| Brand Penetration | Which brands win buyers, and where is brand differentiation real? |
| First Purchase and Repeat | Do new buyers come back, and how fast? |
| Cross-Selling and Basket | Which categories co-purchase, and in which direction? |
| Experiment Planner | What would each test need, can this panel power it, and how do I read a result? |
| Funnel (Synthetic) | How the funnel method works, on generated data. Quarantined. |

![Category adoption overview](reports/figures/01_category_overview.png)

---

## Quick start

```bash
git clone https://github.com/madhvisingh265/category-brand-growth-experimentation.git
cd category-brand-growth-experimentation

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m src.download_data      # fetches the tables via the completejourney package
python -m src.clean              # quality audit, exclusions, analysis table
python -m src.pipeline           # warehouse, all analytics, experiment designs
python -m pytest -q              # 76 tests
streamlit run dashboard/app.py
```

The raw tables are **not** committed. The promotions table alone is about 21 million rows.
`src.download_data` verifies row counts and the household count against the published shape,
and records a SHA-256 for every table in `data/raw/PROVENANCE.json`, so you can confirm you have
the same data this analysis used.

---

## How it is built

```
data/raw/            Complete Journey tables (gitignored) + PROVENANCE.json
data/processed/      analysis table, DuckDB file, outputs (gitignored)
sql/                 01_build_model.sql + 10 business queries
src/                 download, clean, warehouse, pipeline
src/analytics/       penetration, brands, repeat_behaviour, basket,
                     promotions, experiments, synthetic_funnel
dashboard/           Streamlit app (app.py + views/)
tests/               76 pytest tests, including independent recomputation
reports/             business recommendations, measured-vs-simulated ledger, figures
docs/                data quality report, data dictionary
```

Every SQL query in `sql/queries/` answers a stated business question, and the Python
implementation of the same metric is tested against it in
`tests/test_independent_recompute.py`. That is the guard against a metric being wrong in both
the code and its own test.

---

## Testing

```bash
python -m pytest -q     # 76 passed
```

- **Cleaning:** fuel removed, discount signs, derived-flag consistency.
- **Denominators:** a hand-built toy panel with a known answer, plus bounds on every rate.
- **Brand gates:** the concentration guard, and its precedence when several gates fail.
- **Censoring:** restricted rate versus a hand-computed example; Kaplan-Meier against the
  empirical CDF when there is no censoring; no same-day "repeats".
- **Basket arithmetic:** lift symmetry, confidence = support ÷ antecedent support, thresholds.
- **Experiments:** sample size against a textbook value, power monotonicity, MDE inversion.
- **Synthetic funnel:** every row and output labelled, purchase anchor count equals real purchases.
- **Independent recomputation:** SQL and Python agree on penetration, adoption, co-occurrence
  lift, and totals.

During the build the suite caught one real code bug: a second basket on the same day was counted
as a repeat at zero elapsed days, which inflated every short-window rate. It also caught two
errors in my own test logic, a censoring-direction claim stated too strongly and a label-precedence
assumption, both corrected. A dominance artefact in brand adoption (one manufacturer code covering
almost all of a category) was found by inspecting the output, then made a tested gate.

---

## Limitations

1. **Households, not retailers.** A US grocer's shoppers, one year. Not a B2B platform.
2. **One year of data.** Purchases before 2017 are unobserved, so "first observed" is not "first
   ever". Adoption rates are upper bounds on true new-to-category behaviour.
3. **Brand is a proxy.** Manufacturer codes are anonymised and one manufacturer can own several
   brands. Brand variety is under-counted.
4. **Repeat rates use a 90-day window and drop short-follow-up households.** The headline
   repeat rate (`repeat_rate_pct`, `post_adoption_repeat_pct`) only counts adopters observed for
   at least 90 days, so it rests on fewer households than the adopter count (23.6% of category
   adopters are excluded). The Kaplan-Meier curve uses everyone. The opportunity scores take this
   restricted rate as an input and remain prioritisation scores, not forecasts.
5. **No experiment has been run.** Designs A and B cannot be powered from this panel.
6. **Campaign and coupon effects are unidentified.** Selection is confirmed by the pre-period
   check. No effect size is claimed.
7. **No browsing data.** The funnel page is synthetic, and it is labelled as such everywhere.

---

## Data source and licence

84.51 (2017). *The Complete Journey*. Accessed via the `completejourney` data package
(Boehmke, B. & Mortimer, S.). <https://github.com/bradleyboehmke/completejourney>. Licensed
**CC0 1.0 Universal**. The data is not redistributed in this repository. The code is MIT licensed.
