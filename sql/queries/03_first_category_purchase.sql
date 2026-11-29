-- BUSINESS QUESTION
-- How many households make a FIRST purchase in each category during the
-- measurement window, out of those who could have?
--
-- The washout design: weeks 1-13 observe what a household already buys;
-- weeks 14-53 measure adoption. A household that bought the category in the
-- washout is excluded from the denominator - it cannot "adopt" something it
-- already buys.
--
-- Eligibility also requires activity in BOTH windows: a household that stops
-- shopping cannot adopt, and leaving it in the denominator understates
-- adoption.
WITH adoption_base AS (
    SELECT household_id
    FROM dim_household
    WHERE active_in_washout = 1 AND active_in_measurement = 1
),
prior AS (
    SELECT DISTINCT product_category, household_id
    FROM fct_hh_category
    WHERE bought_in_washout = 1
),
eligible AS (
    SELECT c.product_category, b.household_id
    FROM (SELECT DISTINCT product_category FROM fct_line) c
    CROSS JOIN adoption_base b
    LEFT JOIN prior p
           ON p.product_category = c.product_category
          AND p.household_id     = b.household_id
    WHERE p.household_id IS NULL
),
adopters AS (
    SELECT h.product_category, h.household_id, h.first_measurement_date, h.spend
    FROM fct_hh_category h
    JOIN eligible e
      ON e.product_category = h.product_category
     AND e.household_id     = h.household_id
    WHERE h.bought_in_measurement = 1
)
SELECT
    e.product_category,
    COUNT(DISTINCT e.household_id)                                AS eligible_households,
    COUNT(DISTINCT a.household_id)                                AS new_adopters,
    ROUND(100.0 * COUNT(DISTINCT a.household_id)
          / NULLIF(COUNT(DISTINCT e.household_id), 0), 2)         AS adoption_rate_pct,
    COUNT(DISTINCT e.household_id) - COUNT(DISTINCT a.household_id) AS headroom_households,
    ROUND(SUM(a.spend), 2)                                        AS adopter_spend,
    ROUND(SUM(a.spend) / NULLIF(COUNT(DISTINCT a.household_id), 0), 2) AS spend_per_adopter
FROM eligible e
LEFT JOIN adopters a
       ON a.product_category = e.product_category
      AND a.household_id     = e.household_id
GROUP BY e.product_category
HAVING COUNT(DISTINCT e.household_id) >= 100
ORDER BY new_adopters DESC;
