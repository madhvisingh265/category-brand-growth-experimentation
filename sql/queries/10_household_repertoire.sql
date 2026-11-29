-- BUSINESS QUESTION
-- How many categories does a household buy, and how concentrated is spend in
-- the widest-shopping households? This tells us whether category expansion is
-- a broad opportunity or a question of moving a narrow tail.
WITH hh AS (
    SELECT household_id, categories_bought, brands_bought, baskets,
           total_spend, active_weeks
    FROM dim_household
),
banded AS (
    SELECT *,
           NTILE(10) OVER (ORDER BY categories_bought) AS repertoire_decile
    FROM hh
)
SELECT
    repertoire_decile,
    COUNT(*)                            AS households,
    MIN(categories_bought)              AS min_categories,
    MAX(categories_bought)              AS max_categories,
    ROUND(AVG(categories_bought), 1)    AS avg_categories,
    ROUND(AVG(brands_bought), 1)        AS avg_brands,
    ROUND(AVG(baskets), 1)              AS avg_baskets,
    ROUND(AVG(total_spend), 2)          AS avg_spend,
    ROUND(SUM(total_spend), 2)          AS total_spend,
    ROUND(100.0 * SUM(total_spend) / SUM(SUM(total_spend)) OVER (), 2) AS pct_of_spend,
    ROUND(100.0 * SUM(SUM(total_spend)) OVER (ORDER BY repertoire_decile DESC)
          / SUM(SUM(total_spend)) OVER (), 2) AS cumulative_pct_from_widest
FROM banded
GROUP BY repertoire_decile
ORDER BY repertoire_decile;
