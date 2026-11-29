-- BUSINESS QUESTION
-- Among households that already buy a category, how many try a brand they had
-- not bought before? This is the 'new-to-brand' metric.
--
-- Denominator = category buyers in the adoption base who did NOT buy this
-- brand during the washout window.
WITH adoption_base AS (
    SELECT household_id FROM dim_household
    WHERE active_in_washout = 1 AND active_in_measurement = 1
),
category_buyers AS (
    SELECT DISTINCT c.product_category, c.household_id
    FROM fct_hh_category c
    JOIN adoption_base b USING (household_id)
),
brand_prior AS (
    SELECT DISTINCT product_category, brand_id, household_id
    FROM fct_hh_brand
    WHERE bought_in_washout = 1
),
brand_universe AS (
    SELECT product_category, brand_id
    FROM fct_hh_brand
    GROUP BY product_category, brand_id
    HAVING COUNT(DISTINCT household_id) >= 30
),
eligible AS (
    SELECT u.product_category, u.brand_id, cb.household_id
    FROM brand_universe u
    JOIN category_buyers cb USING (product_category)
    LEFT JOIN brand_prior bp
           ON bp.product_category = u.product_category
          AND bp.brand_id         = u.brand_id
          AND bp.household_id     = cb.household_id
    WHERE bp.household_id IS NULL
),
adopters AS (
    SELECT hb.product_category, hb.brand_id, hb.household_id,
           hb.spend, hb.baskets, hb.ever_used_coupon
    FROM fct_hh_brand hb
    JOIN eligible e
      ON e.product_category = hb.product_category
     AND e.brand_id         = hb.brand_id
     AND e.household_id     = hb.household_id
    WHERE hb.bought_in_measurement = 1
)
SELECT
    e.product_category,
    e.brand_id,
    COUNT(DISTINCT e.household_id)                                   AS eligible_category_buyers,
    COUNT(DISTINCT a.household_id)                                   AS new_brand_adopters,
    ROUND(100.0 * COUNT(DISTINCT a.household_id)
          / NULLIF(COUNT(DISTINCT e.household_id), 0), 2)            AS brand_adoption_rate_pct,
    -- Of those who tried it, how many came back for a second basket?
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN a.baskets >= 2 THEN a.household_id END)
          / NULLIF(COUNT(DISTINCT a.household_id), 0), 2)            AS post_adoption_repeat_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN a.ever_used_coupon = 1 THEN a.household_id END)
          / NULLIF(COUNT(DISTINCT a.household_id), 0), 2)            AS coupon_assisted_pct,
    ROUND(SUM(a.spend) / NULLIF(COUNT(DISTINCT a.household_id), 0), 2) AS spend_per_adopter
FROM eligible e
LEFT JOIN adopters a
       ON a.product_category = e.product_category
      AND a.brand_id         = e.brand_id
      AND a.household_id     = e.household_id
GROUP BY e.product_category, e.brand_id
HAVING COUNT(DISTINCT a.household_id) >= 30
ORDER BY new_brand_adopters DESC;
