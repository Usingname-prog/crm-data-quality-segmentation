WITH customer_stats AS (
 SELECT customer_id, COUNT(*) AS order_count,
        ROUND(SUM(amount_eur), 2) AS total_spend_eur,
        CAST(julianday(:as_of) - julianday(MAX(order_date)) AS INTEGER) AS recency_days
 FROM valid_orders
 GROUP BY customer_id
)
SELECT customer_id, order_count, total_spend_eur, recency_days,
       CASE WHEN recency_days <= 60 AND order_count >= 3 AND total_spend_eur >= 250 THEN 'Champions'
            WHEN recency_days <= 90 AND order_count >= 2 THEN 'Loyal'
            WHEN recency_days > 180 THEN 'At risk'
            ELSE 'Developing' END AS segment
FROM customer_stats
ORDER BY customer_id;
