-- ============================================================================
-- 01_build_model.sql
-- Analytical data model for the category and brand adoption engine.
--
-- Input : table `transactions` (from data/processed/transactions_clean.parquet)
--         plus the raw lookup tables registered by src/warehouse.py
--
-- Grain notes
--   transactions          one row per transaction line
--   fct_line              one row per line, analysis fields only
--   fct_basket            one row per basket (a shopping trip)
--   fct_basket_category   one row per basket x category  (basket analysis)
--   dim_household         one row per household
--   dim_product           one row per product
--   fct_hh_category       one row per household x category, with first/last
--   fct_hh_brand          one row per household x category x brand proxy
--
-- A note on 'brand': the source `brand` column holds only National/Private.
-- brand_id is manufacturer_id, used as an anonymised BRAND PROXY. See
-- src/analytics/brands.py for the full justification and its limits.
-- ============================================================================

-- ---------------------------------------------------------------------------
-- Lines
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW fct_line AS
SELECT
    household_id,
    basket_id,
    store_id,
    product_id,
    product_category,
    product_type,
    department,
    brand_id,
    brand_tier,
    quantity,
    sales_value,
    retail_disc,
    coupon_disc,
    coupon_match_disc,
    total_discount,
    gross_value,
    has_coupon,
    week,
    transaction_date,
    in_washout,
    in_measurement
FROM transactions;

-- ---------------------------------------------------------------------------
-- Baskets: one shopping trip. A 'repeat purchase' means a second basket,
-- never a second line inside the same basket.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW fct_basket AS
SELECT
    basket_id,
    ANY_VALUE(household_id)                       AS household_id,
    ANY_VALUE(store_id)                           AS store_id,
    MIN(transaction_date)                         AS basket_date,
    MIN(week)                                     AS week,
    COUNT(*)                                      AS lines,
    COUNT(DISTINCT product_category)              AS categories,
    COUNT(DISTINCT product_id)                    AS products,
    SUM(sales_value)                              AS basket_value,
    SUM(total_discount)                           AS basket_discount,
    MAX(CASE WHEN has_coupon THEN 1 ELSE 0 END)   AS used_coupon
FROM fct_line
GROUP BY basket_id;

CREATE OR REPLACE VIEW fct_basket_category AS
SELECT
    basket_id,
    ANY_VALUE(household_id)  AS household_id,
    product_category,
    COUNT(*)                 AS lines,
    SUM(sales_value)         AS spend
FROM fct_line
GROUP BY basket_id, product_category;

-- ---------------------------------------------------------------------------
-- Households
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW dim_household AS
SELECT
    household_id,
    MIN(transaction_date)                                           AS first_seen,
    MAX(transaction_date)                                           AS last_seen,
    COUNT(DISTINCT basket_id)                                       AS baskets,
    COUNT(DISTINCT week)                                            AS active_weeks,
    COUNT(DISTINCT product_category)                                AS categories_bought,
    COUNT(DISTINCT brand_id)                                        AS brands_bought,
    SUM(sales_value)                                                AS total_spend,
    SUM(sales_value) / NULLIF(COUNT(DISTINCT basket_id), 0)         AS avg_basket_value,
    MAX(CASE WHEN in_washout     THEN 1 ELSE 0 END)                 AS active_in_washout,
    MAX(CASE WHEN in_measurement THEN 1 ELSE 0 END)                 AS active_in_measurement
FROM fct_line
GROUP BY household_id;

CREATE OR REPLACE VIEW dim_product AS
SELECT
    product_id,
    ANY_VALUE(department)       AS department,
    ANY_VALUE(product_category) AS product_category,
    ANY_VALUE(product_type)     AS product_type,
    ANY_VALUE(brand_id)         AS brand_id,
    ANY_VALUE(brand_tier)       AS brand_tier,
    COUNT(DISTINCT household_id) AS buyers,
    SUM(sales_value)            AS spend
FROM fct_line
GROUP BY product_id;

-- ---------------------------------------------------------------------------
-- Household x category: the table every adoption metric is built from.
--
-- first_purchase_date is the first purchase OBSERVED IN THIS FILE. It is not
-- the household's first ever purchase of the category - prior history is
-- unobserved. bought_in_washout is what makes the adoption definition safe:
-- a household that already bought the category in the look-back window is not
-- a new adopter, whatever the measurement window shows.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW fct_hh_category AS
SELECT
    household_id,
    product_category,
    MIN(transaction_date)                                            AS first_purchase_date,
    MAX(transaction_date)                                            AS last_purchase_date,
    COUNT(DISTINCT basket_id)                                        AS baskets,
    SUM(sales_value)                                                 AS spend,
    SUM(quantity)                                                    AS units,
    COUNT(DISTINCT brand_id)                                         AS brands_bought,
    MAX(CASE WHEN in_washout     THEN 1 ELSE 0 END)                  AS bought_in_washout,
    MAX(CASE WHEN in_measurement THEN 1 ELSE 0 END)                  AS bought_in_measurement,
    MIN(CASE WHEN in_measurement THEN transaction_date END)          AS first_measurement_date,
    MAX(CASE WHEN has_coupon THEN 1 ELSE 0 END)                      AS ever_used_coupon
FROM fct_line
GROUP BY household_id, product_category;

CREATE OR REPLACE VIEW fct_hh_brand AS
SELECT
    household_id,
    product_category,
    brand_id,
    MIN(transaction_date)                                            AS first_purchase_date,
    COUNT(DISTINCT basket_id)                                        AS baskets,
    SUM(sales_value)                                                 AS spend,
    MAX(CASE WHEN in_washout     THEN 1 ELSE 0 END)                  AS bought_in_washout,
    MAX(CASE WHEN in_measurement THEN 1 ELSE 0 END)                  AS bought_in_measurement,
    MAX(CASE WHEN has_coupon THEN 1 ELSE 0 END)                      AS ever_used_coupon
FROM fct_line
GROUP BY household_id, product_category, brand_id;
