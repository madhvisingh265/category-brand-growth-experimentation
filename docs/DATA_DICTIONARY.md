# Data Dictionary — Category & Brand Adoption Lab

Three layers: the raw tables as published, the cleaned analysis table, and the analytical model.

## 1. Raw tables (`data/raw/*.parquet`)

**transactions** — one row per product line
| Column | Type | Description |
|---|---|---|
| household_id | int | Household identifier (2,469 distinct) |
| store_id | int | Store identifier (457 distinct) |
| basket_id | int | One shopping trip (155,848 distinct in raw file) |
| product_id | int | Product identifier |
| quantity | int | Units. Fuel records carry fractional volume up to 89,638. |
| sales_value | float | Line value in USD |
| retail_disc | float | Retailer discount, positive magnitude |
| coupon_disc | float | Manufacturer coupon discount, positive magnitude |
| coupon_match_disc | float | Retailer coupon match, positive magnitude |
| week | int | Retail week, 1 to 53 |
| transaction_timestamp | datetime | Line timestamp |

**products** — one row per product
| Column | Type | Description |
|---|---|---|
| product_id | int | Key |
| manufacturer_id | int | Anonymised manufacturer code. **Used as the brand proxy.** |
| department | string | e.g. GROCERY, DRUG GM, FUEL |
| brand | string | `National` or `Private` only. **A tier flag, not a name.** |
| product_category | string | 303 distinct values, 540 nulls |
| product_type | string | Finer subdivision |
| package_size | string | Free text, often null |

**campaigns** — household to campaign pairs (6,589)
**campaign_descriptions** — campaign type (A/B/C) and active dates (27)
**coupons** — coupon UPC to product and campaign (116,204)
**coupon_redemptions** — household redemption events (2,102)
**promotions** — store display and mailer placement by product and week (20.9M; not used)
**demographics** — household attributes for 801 households (not used)

## 2. Analysis table (`data/processed/transactions_clean.parquet`)

1,445,025 rows. Raw line fields plus:

| Field | Definition |
|---|---|
| product_category, department, product_type, brand | Joined from products |
| brand_id | = manufacturer_id |
| brand_tier | = brand |
| transaction_date | Date part of timestamp |
| total_discount | retail_disc + coupon_disc + coupon_match_disc |
| has_coupon | coupon_disc > 0 or coupon_match_disc > 0 |
| gross_value | sales_value + total_discount |
| in_washout | week between 1 and 13 |
| in_measurement | week between 14 and 53 |
| cat_brand | Concatenated key, for convenience |

Excluded before this table is written: fuel, COUPON/MISC ITEMS, gift cards, null category,
unmatched products. See `DATA_QUALITY_REPORT.md`.

## 3. Analytical model (`data/processed/journey.duckdb`)

Built by `sql/01_build_model.sql`.

| Object | Grain | Key fields |
|---|---|---|
| fct_line | line | all analysis fields |
| fct_basket | basket | household, week, lines, categories, products, basket_value, used_coupon |
| fct_basket_category | basket × category | lines, spend |
| dim_household | household | first_seen, last_seen, baskets, active_weeks, categories_bought, brands_bought, total_spend, active_in_washout, active_in_measurement |
| dim_product | product | department, category, brand_id, buyers, spend |
| fct_hh_category | household × category | first_purchase_date, first_measurement_date, bought_in_washout, bought_in_measurement, spend, ever_used_coupon |
| fct_hh_brand | household × category × brand | first_purchase_date, baskets, bought_in_washout, bought_in_measurement, spend |

## 4. Metric definitions

| Metric | Formula | Denominator |
|---|---|---|
| Category penetration | buyers ÷ all households | **All households (D1)** |
| Brand penetration | buyers of brand ÷ buyers of category | **Category buyers** |
| Value share | brand spend ÷ category spend | Category spend |
| Category adoption rate | new adopters ÷ eligible | **Adoption base minus washout buyers of the category (D2)** |
| Brand adoption rate | new brand adopters ÷ eligible | Category buyers in adoption base minus washout buyers of this brand |
| Restricted repeat at W days | repeaters within W ÷ households observed ≥ W days | **Households with full window** |
| Naive repeat at W days | repeaters within W ÷ all adopters | All adopters. **Biased low; shown for comparison only.** |
| `repeat_rate_pct` (category) | repeaters on a later day within 90 days ÷ adopters observed ≥ 90 days | Adopters with full 90-day window (`at_risk`) |
| `post_adoption_repeat_pct` (brand) | same definition, per category-brand pair | Brand adopters with full 90-day window (`adopters_at_risk`) |
| `repeat_rate_naive_pct`, `post_adoption_repeat_naive_pct` | any-time repeaters ÷ all adopters | All adopters. Comparison only. |
| Kaplan-Meier repeat by t | 1 − S(t) | Risk set at each event time |
| Lift(A,B) | conf(A→B) ÷ P(B) | Baskets |
| Confidence(A→B) | P(B given A) | Baskets containing A |
| Attach rate (Design C) | households buying consequent ÷ eligible | Eligible in arm |
| Loyalty share | top brand's share of a household's category spend, averaged | Households buying the category |

Adoption base (D2): households active in both the washout and measurement windows. Households
that stop shopping cannot adopt, and leaving them in the denominator would understate adoption.
