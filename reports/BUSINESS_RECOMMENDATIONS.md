# Business Recommendations — Category & Brand Adoption

Audience: a category or growth owner deciding where to test next.
Every figure is computed from The Complete Journey transactions unless marked otherwise
(see [MEASURED_VS_SIMULATED.md](MEASURED_VS_SIMULATED.md)). Nothing recommended here has been
tested. Each recommendation names the experiment that would test it.

---

## The one-paragraph version

Most of this shopper base already buys the core categories: the median category reaches about a
quarter of households, and only 7 of 300 reach 80%. Growth is therefore a question of **which
minority categories to open up**, and of **which brands can win trial and keep it**. The data
points to a small set of concrete options: infant formula and diapers rank highest on headroom
times value, a handful of complementary pairs (pasta sauce with noodles, deli meat with cheese)
show strong co-purchase, and switching happens in only 20 categories, so brand-trial incentives
belong in those and not across the store. None of it is proven. Each needs an experiment,
and two of the three designs cannot be powered from this panel.

---

## 1. Where category headroom is

Penetration sits at a median of **24.81%** of households. Adoption among households that did not
buy a category in the look-back runs at a median **18.24%**. The largest prioritised opportunities:

| Category | Households not yet adopting | Adoption rate | Spend per adopter | 90-day repeat (adopters with full window) |
|---|---|---|---|---|
| Infant formula | 1,942 | 8.0% | $73.11 | 49.6% (n=119) |
| Diapers and disposables | 1,781 | 11.6% | $34.48 | 43.4% (n=175) |
| Prepaid wireless | 2,049 | 5.1% | $43.67 | 25.7% (n=74) |
| Baby foods | 1,849 | 9.4% | $19.25 | 52.3% (n=132) |
| Imported wine | 1,971 | 7.9% | $25.64 | 35.9% (n=117) |

The repeat column rests on 74 to 132 adopters per category, so each figure carries wide uncertainty and should be read as a ranking input, not a precise rate.

**Implication.** Infant formula is the single clearest case: high spend per adopter and a large
untried base, in a category where repeat is naturally high because the purchase is recurring. Its
low adoption rate says most households never start, which makes the barrier the question, not
the product.

> Caveat: these scores assume a non-adopter converts like an observed adopter. The experiment
> design for category discovery (Design A) exists to test that assumption, and in this panel
> it cannot be powered. See §5.

## 2. Which brands can win trial and keep it?

Across 1,520 measured category-brand pairs the median brand adoption rate is **9.59%**, and the
median 90-day repeat among triers is **18.48%**. That rate counts only triers observed for at
least 90 days after their first purchase, and a repeat must fall on a later day.

Two reads of that repeat figure:
- It is a restricted rate: it drops triers with under 90 days of follow-up, which makes it
  noisier than the curve below but free of the December-trier bias.
- The Kaplan-Meier figure, which uses every trier, is **23.72% by 90 days** for brands, against
  **36.15%** for categories. A brand is a narrower behaviour than a category, so fewer triers return to the
  same brand.

**Implication.** Brand trial is the scarce event; brand stickiness is the constraint. A trial
incentive that buys a first purchase without a repeat is a discount. Judge any brand offer on
repeat at full price, not on trial volume.

## 3. Where switching happens, and where it does not

Of 207 profiled categories, **20** are switching categories (multi-brand buyers with low loyalty
share), **95** are habit categories where the typical household's spend concentrates on one brand
(median loyalty share 0.86), and 92 are mixed.

**Implication.** Brand-trial incentives belong in the 20 switching categories. In the habit
categories the same budget is better spent defending share, because switching is already
expensive for the shopper and a discount buys margin, not loyalty.

## 4. Which complementary pairs deserve a test

Strongest pairs by lift, all with at least 200 shared baskets:

| Pair | Lift | Confidence (A → B) | Reverse confidence |
|---|---|---|---|
| Pasta sauce ↔ dry noodles/pasta | 9.87 | 54.7% (sauce → pasta) | 45.1% (pasta → sauce) |
| Deli meats ↔ cheeses | 9.33 | 63.2% (cheese → deli) | 42.4% (deli → cheese) |
| Onions ↔ peppers | 6.68 | 41.9% (peppers → onions) | 22.4% (onions → peppers) |

The most actionable asymmetry is **hot dogs → buns**: 69.6% of hot-dog baskets contain buns, but
only 13.0% of bun baskets contain hot dogs. The recommendation points from hot dogs to buns, not
the reverse. Cheese → buns (59.3% vs 11.2%) and peanut butter → buns (59.3% vs 10.0%) show the
same pattern.

**Implication.** Pasta sauce to noodles is the cleanest complementary test: a plausible shared
meal, high lift, and enough baskets to measure. Deli to cheese is the largest by volume. Each is a
hypothesis. Design C tests whether a recommendation moves attach rate at all.

> Caveat: association is not causation. Shared occasion (a meal) and shelf adjacency both produce
> lift without any complementarity that a recommendation could create.

## 5. Which experiments can be run

| Design | Feasible in this panel? | Why |
|---|---|---|
| **A.** Category discovery via placement | **No** | Baseline 8.0%; a 15% relative lift needs ~8,600 households per arm; the eligible pool is 2,111 |
| **B.** First-time brand adoption via incentive | **No** | Baseline 1.7%; needs ~42,000 per arm; the pool is 1,892 |
| **C.** Complementary recommendations | **Yes** | Baseline attach rate 63%; needs ~380 per arm; the pool is 873 |

**Implication.** Design C is the one that can produce a result from this data. Designs A and B
need live traffic, or a far larger panel. Stating that plainly is more useful than running an
underpowered test and calling the outcome a finding. The smallest lift Design A could detect with
the available pool is about 41% relative, which is not a credible business expectation for a
placement change.

## 6. What the campaign and coupon data can and cannot say

This is the part of the data most likely to be misread. Campaign-targeted households spend far
more than untargeted ones, and a naive comparison would call that a campaign effect. The
pre-period check rules that out. Before the analysed campaigns ran, the targeted and untargeted
groups already differed on every washout metric (standardised differences from 1.0 to 1.9, against
a threshold of 0.1). The gap measures who was chosen, not what the campaign did.

Coupon-assisted first purchases repeat at 21.6% by 90 days against 24.5% for other first purchases.
That is also self-selected, and no conclusion follows.

**Implication.** No campaign or coupon effect size can be claimed from this data. A randomised
holdout is the only route to one, and that is the structure Design B specifies.

## 7. What to monitor after any intervention

| Intervention | Primary KPI | Guardrail |
|---|---|---|
| Category discovery (A) | First-time category purchase rate, vs randomised control | Total basket value; substitute-category spend |
| Brand incentive (B) | First-time brand purchase rate | **Repeat at full price within 60 days**; category margin |
| Complementary recommendation (C) | Attach rate of the recommended category | Total basket value; dismissal rate |

A brand win that does not repeat at full price, or a category win funded by a fall elsewhere in
the basket, should not be reported as growth.

---

## What this analysis cannot tell you

- Whether any recommendation works. None has been tested.
- Anything about purchases before January 2017, which are unobserved.
- Brand identity. Brands are anonymised manufacturer codes, so brands can be tracked but not
  named, and one manufacturer may own several brands.
- Anything about the funnel. The dataset has no browsing or cart events. The Funnel page is
  synthetic and is not evidence about real behaviour.
