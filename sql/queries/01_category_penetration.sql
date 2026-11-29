-- BUSINESS QUESTION
-- Which categories do most of our households actually buy, and which large
-- categories are bought by surprisingly few of them?
--
-- Penetration denominator = ALL households in the analysis universe.
-- Quoting penetration without naming this denominator is the most common way
-- the metric misleads.
WITH base AS (
    SELECT COUNT(DISTINCT household_id) AS all_households
    FROM fct_line
),
cat AS (
    SELECT
        product_category,
        COUNT(DISTINCT household_id) AS buyers,
        COUNT(DISTINCT basket_id)    AS baskets,
        SUM(sales_value)             AS spend,
        COUNT(DISTINCT brand_id)     AS brands
    FROM fct_line
    GROUP BY product_category
)
SELECT
    c.product_category,
    c.buyers,
    b.all_households                                        AS denominator,
    ROUND(100.0 * c.buyers / b.all_households, 2)           AS penetration_pct,
    ROUND(c.spend, 2)                                       AS spend,
    ROUND(100.0 * c.spend / SUM(c.spend) OVER (), 2)        AS spend_share_pct,
    ROUND(c.spend / c.buyers, 2)                            AS spend_per_buyer,
    ROUND(1.0 * c.baskets / c.buyers, 2)                    AS baskets_per_buyer,
    c.brands,
    -- Rank within the whole store so a category manager can see where it sits.
    RANK() OVER (ORDER BY c.spend DESC)                     AS spend_rank,
    RANK() OVER (ORDER BY c.buyers DESC)                    AS penetration_rank
FROM cat c CROSS JOIN base b
ORDER BY c.spend DESC;
