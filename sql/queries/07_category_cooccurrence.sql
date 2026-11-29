-- BUSINESS QUESTION
-- Which category pairs appear in the same basket far more often than chance
-- would predict - and in which DIRECTION is the relationship strong?
--
-- Confidence is asymmetric and that asymmetry is the actionable part:
-- if 60% of cereal baskets contain milk but only 8% of milk baskets contain
-- cereal, the recommendation points from cereal to milk, not the reverse.
--
-- Lift is symmetric and is NOT causal. Shared occasion, shared shopper and
-- existing store adjacency all produce high lift with no complementarity.
WITH totals AS (
    SELECT COUNT(DISTINCT basket_id) AS n_baskets FROM fct_basket
),
cat_baskets AS (
    SELECT product_category, COUNT(DISTINCT basket_id) AS baskets
    FROM fct_basket_category
    GROUP BY product_category
),
pairs AS (
    SELECT a.product_category AS antecedent,
           b.product_category AS consequent,
           COUNT(DISTINCT a.basket_id) AS pair_baskets
    FROM fct_basket_category a
    JOIN fct_basket_category b
      ON a.basket_id = b.basket_id
     AND a.product_category <> b.product_category
    GROUP BY 1, 2
    HAVING COUNT(DISTINCT a.basket_id) >= 200
)
SELECT
    p.antecedent,
    p.consequent,
    p.pair_baskets,
    ROUND(1.0 * p.pair_baskets / t.n_baskets, 5)                  AS support,
    ROUND(1.0 * p.pair_baskets / ca.baskets, 4)                   AS confidence,
    ROUND((1.0 * p.pair_baskets / ca.baskets)
          / (1.0 * cb.baskets / t.n_baskets), 3)                  AS lift,
    ROUND(1.0 * p.pair_baskets / t.n_baskets
          - (1.0 * ca.baskets / t.n_baskets)
          * (1.0 * cb.baskets / t.n_baskets), 5)                  AS leverage
FROM pairs p
JOIN cat_baskets ca ON ca.product_category = p.antecedent
JOIN cat_baskets cb ON cb.product_category = p.consequent
CROSS JOIN totals t
WHERE (1.0 * p.pair_baskets / ca.baskets)
      / (1.0 * cb.baskets / t.n_baskets) >= 1.2
ORDER BY lift DESC
LIMIT 200;
