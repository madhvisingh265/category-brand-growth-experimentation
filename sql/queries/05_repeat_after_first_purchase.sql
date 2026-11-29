-- BUSINESS QUESTION
-- After a household buys a category for the first time, how quickly does it
-- buy again - and how much of the apparent "no repeat" is simply households
-- that ran out of observation window?
--
-- RIGHT-CENSORING is handled explicitly. A household adopting in week 50 has
-- ~14 days left in the data. Counting it in a "repeat within 90 days" rate
-- guarantees a false negative, so the restricted rate below only counts
-- households that had the full window available.
WITH adoption_base AS (
    SELECT household_id FROM dim_household
    WHERE active_in_washout = 1 AND active_in_measurement = 1
),
first_buy AS (
    SELECT h.household_id, h.product_category, h.first_measurement_date AS first_date
    FROM fct_hh_category h
    JOIN adoption_base b USING (household_id)
    WHERE h.bought_in_washout = 0
      AND h.bought_in_measurement = 1
),
trips AS (
    SELECT DISTINCT bc.household_id, bc.product_category, b.basket_date
    FROM fct_basket_category bc
    JOIN fct_basket b USING (basket_id)
),
next_trip AS (
    SELECT f.household_id, f.product_category, f.first_date,
           MIN(t.basket_date) AS second_date
    FROM first_buy f
    LEFT JOIN trips t
           ON t.household_id     = f.household_id
          AND t.product_category = f.product_category
          AND t.basket_date      > f.first_date
    GROUP BY f.household_id, f.product_category, f.first_date
),
scored AS (
    SELECT n.*,
           DATE_DIFF('day', n.first_date, (SELECT MAX(transaction_date) FROM fct_line))
               AS days_observed,
           DATE_DIFF('day', n.first_date, n.second_date) AS days_to_repeat
    FROM next_trip n
)
SELECT
    product_category,
    COUNT(*)                                                       AS adopters,
    MEDIAN(days_observed)                                          AS median_days_observed,
    -- Restricted: denominator is households that COULD have repeated in 30d.
    SUM(CASE WHEN days_observed >= 30 THEN 1 ELSE 0 END)           AS at_risk_30d,
    ROUND(100.0 * SUM(CASE WHEN days_observed >= 30 AND days_to_repeat <= 30
                           THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN days_observed >= 30 THEN 1 ELSE 0 END), 0), 2)
                                                                   AS repeat_30d_pct,
    SUM(CASE WHEN days_observed >= 90 THEN 1 ELSE 0 END)           AS at_risk_90d,
    ROUND(100.0 * SUM(CASE WHEN days_observed >= 90 AND days_to_repeat <= 90
                           THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN days_observed >= 90 THEN 1 ELSE 0 END), 0), 2)
                                                                   AS repeat_90d_pct,
    -- The naive version, shown only so the size of the bias is visible.
    ROUND(100.0 * SUM(CASE WHEN days_to_repeat <= 90 THEN 1 ELSE 0 END)
          / COUNT(*), 2)                                           AS repeat_90d_naive_pct,
    MEDIAN(days_to_repeat)                                         AS median_days_to_repeat
FROM scored
GROUP BY product_category
HAVING COUNT(*) >= 100
ORDER BY adopters DESC;
