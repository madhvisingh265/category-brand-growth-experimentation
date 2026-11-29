# Data Quality Report — The Complete Journey

Generated from `data/processed/dq_report.json` by `src/clean.py`. Figures below are as produced
by the pipeline run recorded in that file.

## Source

| Table | Rows | Notes |
|---|---|---|
| transactions | 1,469,307 | One row per product line per basket |
| products | 92,331 | Attributes per product |
| campaigns | 6,589 | Household to campaign pairs |
| campaign_descriptions | 27 | Campaign type and dates |
| coupons | 116,204 | Coupon UPC to product and campaign |
| coupon_redemptions | 2,102 | Household redemption events |
| demographics | 801 | Partial household coverage; **not used** in the analysis |
| promotions | 20,940,529 | Store display and mailer placement; **not used** in this version |

The source is the `completejourney` package, CC0-licensed, mirroring 84.51°'s study. Households:
2,469 in the file, 2,467 with analysable lines.

## Checks run

| Check | Result |
|---|---|
| Exact duplicate transaction rows | 0 |
| Null values in transaction columns | 0 |
| Null product category | 540 products (2,209 analysis rows, $7,483.79) |
| Transaction lines matching a product | 1,464,471 of 1,469,307 (99.67%) |
| Unmatched lines | 4,836 rows (excluded) |
| Date range | 2017-01-01 to 2018-01-01 (364 days) |
| Partial first and last weeks | Week 1 (2 days) and week 53 (7 days) |
| Negative quantity | 0 |
| Negative sales value | 0 |
| Zero quantity | 8,869 lines |
| Zero sales value | 11,226 lines |
| Quantity outliers | Up to 89,638, all in fuel |

## Exclusions and their effect

| Group | Rows | Spend | Reason |
|---|---|---|---|
| Fuel department | 12,997 | $329,594 | Dispensed fuel. Quantity is a fractional volume, not basket units. |
| COUPON/MISC ITEMS category | 16,073 | $385,972 | Gasoline, gift-card activations, till adjustments. Financial instruments, not product demand. |
| Gift cards elsewhere | 402 | $12,624 | Stored value |
| No product category | 2,209 | $7,484 | Cannot support category analysis |

Total: **1.33% of rows** and **8.99% of spend** removed. The analysis universe is 1,445,025
lines, 2,467 households, 141,243 baskets and 300 categories.

The share of spend (9%) is much larger than the share of rows (1.3%) because fuel lines are few
and expensive. Reporting only the row share would hide the fact that the exclusion is material.

## Findings that shaped the design

**Discount sign.** Discounts are stored as positive magnitudes (0 negative rows in each column).
A convention error here would silently invert every promotion metric, so it is checked by a test.

**Quantity is not comparable across categories.** Fuel is measured in fractional volumes, so
`quantity` is unusable as a units metric until fuel is removed.

**Brand column is a tier flag.** `brand` holds only `National` (1,039,473 lines) or `Private`
(405,552 lines). It cannot be used as a brand dimension.

**Manufacturer concentration.** 5,220 distinct manufacturer codes in the analysis table. The
median category has 17 brand proxies, but 60 categories are over 70% one code. Code 69 is the
retailer's private label across 205 categories. Code 2 is unbranded fresh produce. Both are
retained. A concentration gate excludes dominated categories from brand analysis (207 of 300
categories pass all brand gates).

**Partial weeks.** Week 1 covers two days and week 53 covers seven. Both are kept in the
washout and measurement logic and are flagged in the audit.

**Campaign coverage.** 1,559 of 2,469 households were targeted by at least one campaign (mean
4.23 campaigns per targeted household, maximum 15). 410 households redeemed at least one coupon.
Targeting was selective, and the pre-period check confirms the groups differ before any campaign
in the analysis.

## Limitations of the data

- One year of observation. Purchases before 2017-01-01 are unobserved (left-censoring).
- Households are a shopper panel, not a random sample of the market.
- Brand identifiers are anonymised. A manufacturer code is not a brand name.
- Promotions (display and mailer placement) are present but not analysed in this version.
- Demographics cover 801 households only, too few to support segmentation.
