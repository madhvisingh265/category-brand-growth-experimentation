-- BUSINESS QUESTION
-- Were campaign-targeted households already different from untargeted ones
-- BEFORE the campaigns ran?
--
-- This is the query that decides whether any campaign "result" can be believed.
-- Campaign households were selected, not randomised. If the two groups already
-- differ in the washout window - a period before these campaigns began - then
-- any later difference mixes campaign effect with selection, and the two
-- cannot be separated without a randomised holdout.
WITH targeted AS (
    SELECT DISTINCT household_id, 1 AS is_targeted
    FROM campaigns
),
washout AS (
    SELECT
        household_id,
        SUM(sales_value)                 AS spend,
        COUNT(DISTINCT basket_id)        AS baskets,
        COUNT(DISTINCT product_category) AS categories,
        COUNT(DISTINCT week)             AS active_weeks
    FROM fct_line
    WHERE in_washout
    GROUP BY household_id
),
grouped AS (
    SELECT w.*,
           COALESCE(t.is_targeted, 0) AS is_targeted
    FROM washout w
    LEFT JOIN targeted t USING (household_id)
)
SELECT
    CASE WHEN is_targeted = 1 THEN 'campaign-targeted' ELSE 'not targeted' END AS grp,
    COUNT(*)                        AS households,
    ROUND(AVG(spend), 2)            AS mean_washout_spend,
    ROUND(MEDIAN(spend), 2)         AS median_washout_spend,
    ROUND(AVG(baskets), 2)          AS mean_washout_baskets,
    ROUND(AVG(categories), 2)       AS mean_washout_categories,
    ROUND(AVG(active_weeks), 2)     AS mean_active_weeks
FROM grouped
GROUP BY is_targeted
ORDER BY is_targeted DESC;
