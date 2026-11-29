-- BUSINESS QUESTION
-- Within a category, which brands are bought by what share of that category's
-- buyers - and which brands have a big share of spend but a small share of
-- buyers (a narrow, heavy-buyer brand) or the reverse?
--
-- Denominator = households that bought THE CATEGORY, not all households.
-- Dividing by all households conflates 'people do not buy this category' with
-- 'people buy the category but not this brand'. Only the second is a brand
-- problem, and only the second is fixable by brand marketing.
WITH cat_base AS (
    SELECT product_category,
           COUNT(DISTINCT household_id) AS category_buyers,
           SUM(sales_value)             AS category_spend
    FROM fct_line
    GROUP BY product_category
),
brand AS (
    SELECT product_category, brand_id,
           ANY_VALUE(brand_tier)        AS brand_tier,
           COUNT(DISTINCT household_id) AS buyers,
           SUM(sales_value)             AS spend
    FROM fct_line
    GROUP BY product_category, brand_id
)
SELECT
    b.product_category,
    b.brand_id,
    b.brand_tier,
    b.buyers,
    c.category_buyers                                           AS denominator,
    ROUND(100.0 * b.buyers / c.category_buyers, 2)              AS penetration_among_category_buyers_pct,
    ROUND(100.0 * b.spend / c.category_spend, 2)                AS value_share_pct,
    ROUND(b.spend / b.buyers, 2)                                AS spend_per_buyer,
    -- A brand whose value share far exceeds its buyer share is a heavy-buyer
    -- brand: few households, high spend each.
    ROUND((100.0 * b.spend / c.category_spend)
          - (100.0 * b.buyers / c.category_buyers), 2)          AS value_minus_buyer_share_pp,
    ROW_NUMBER() OVER (PARTITION BY b.product_category
                       ORDER BY b.spend DESC)                   AS rank_in_category
FROM brand b
JOIN cat_base c USING (product_category)
WHERE b.buyers >= 30
QUALIFY rank_in_category <= 10
ORDER BY c.category_spend DESC, rank_in_category;
