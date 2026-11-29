-- BUSINESS QUESTION
-- Where do coupons actually land, and do coupon-assisted first purchases turn
-- into repeat buyers?
--
-- The second half of that question is ASSOCIATIONAL ONLY. Households that
-- redeem coupons selected themselves; they were not randomised. See
-- src/analytics/promotions.py and the pre-period balance check.
WITH cat AS (
    SELECT
        product_category,
        COUNT(DISTINCT basket_id)                                      AS baskets,
        COUNT(DISTINCT CASE WHEN has_coupon THEN basket_id END)        AS coupon_baskets,
        COUNT(DISTINCT household_id)                                   AS buyers,
        COUNT(DISTINCT CASE WHEN has_coupon THEN household_id END)     AS coupon_users,
        SUM(sales_value)                                               AS spend,
        SUM(coupon_disc + coupon_match_disc)                           AS coupon_value,
        SUM(retail_disc)                                               AS retail_disc
    FROM fct_line
    GROUP BY product_category
)
SELECT
    product_category,
    buyers,
    coupon_users,
    ROUND(100.0 * coupon_users / NULLIF(buyers, 0), 2)         AS pct_buyers_using_coupon,
    baskets,
    coupon_baskets,
    ROUND(100.0 * coupon_baskets / NULLIF(baskets, 0), 2)      AS pct_baskets_with_coupon,
    ROUND(spend, 2)                                            AS spend,
    ROUND(coupon_value, 2)                                     AS coupon_value,
    ROUND(100.0 * coupon_value / NULLIF(spend + coupon_value + retail_disc, 0), 2)
                                                               AS coupon_pct_of_gross,
    RANK() OVER (ORDER BY coupon_value DESC)                   AS coupon_spend_rank
FROM cat
WHERE buyers >= 100
ORDER BY coupon_value DESC;
