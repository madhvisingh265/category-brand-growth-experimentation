-- BUSINESS QUESTION
-- How wide is a typical shopping trip, and how does basket value scale with the
-- number of categories in it? This sets the realistic ceiling for any
-- basket-building initiative.
WITH b AS (
    SELECT basket_id, household_id, categories, products, basket_value, used_coupon
    FROM fct_basket
)
SELECT
    categories                                        AS categories_in_basket,
    COUNT(*)                                          AS baskets,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_baskets,
    ROUND(AVG(basket_value), 2)                       AS avg_basket_value,
    ROUND(MEDIAN(basket_value), 2)                    AS median_basket_value,
    ROUND(AVG(products), 2)                           AS avg_products,
    ROUND(100.0 * AVG(used_coupon), 2)                AS pct_using_coupon,
    ROUND(SUM(basket_value), 2)                       AS total_value,
    ROUND(100.0 * SUM(basket_value) / SUM(SUM(basket_value)) OVER (), 2) AS pct_of_value,
    -- Cumulative share of value: how much of revenue sits in wide baskets.
    ROUND(100.0 * SUM(SUM(basket_value)) OVER (ORDER BY categories)
          / SUM(SUM(basket_value)) OVER (), 2)        AS cumulative_pct_of_value
FROM b
GROUP BY categories
ORDER BY categories;
