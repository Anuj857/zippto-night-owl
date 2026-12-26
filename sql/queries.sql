-- =========================================================
-- Zippto Night Owl — Reproducible SQL Audit (Q1–Q12 + M4)
-- Engine: DuckDB
-- =========================================================

-- Q1: Delivered orders after cleaning (16 weeks)
SELECT COUNT(*) AS delivered_orders
FROM clean_orders;

-- Q2: Net GMV by city since launch (ranked)
SELECT
    city_clean,
    ROUND(SUM(gmv - COALESCE(refunded_gmv, 0)), 2) AS net_gmv
FROM clean_orders
WHERE since_launch = TRUE
GROUP BY 1
ORDER BY 2 DESC;

-- Q3: Night order share since launch (%)
SELECT
    ROUND(100.0 * AVG(CASE WHEN hour_band = 'Night' THEN 1.0 ELSE 0.0 END), 2) AS night_share_pct
FROM clean_orders
WHERE since_launch = TRUE;

-- Q4: Average Order Value (GMV) by hour band
SELECT
    hour_band,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_orders
WHERE since_launch = TRUE
GROUP BY 1
ORDER BY 1;

-- Q5: On-time delivery rate (%)
SELECT
    hour_band,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS ontime_pct
FROM clean_orders
WHERE since_launch = TRUE
GROUP BY 1
ORDER BY 1;

-- Q6 & Q7: Night CM per order after ₹2,300/store-night fixed cost (by city)
WITH night_orders AS (
    SELECT
        city_clean,
        COUNT(*) AS night_orders,
        SUM(variable_cm) AS total_variable_cm
    FROM clean_orders
    WHERE since_launch = TRUE AND hour_band = 'Night'
    GROUP BY 1
),
night_fixed AS (
    SELECT
        city_clean,
        SUM(fixed_night_cost) AS fixed_night_cost
    FROM night_store_spine
    GROUP BY 1
)
SELECT
    COALESCE(o.city_clean, f.city_clean) AS city_clean,
    COALESCE(o.night_orders, 0) AS night_orders,
    ROUND(COALESCE(o.total_variable_cm, 0), 2) AS total_variable_cm,
    ROUND(COALESCE(f.fixed_night_cost, 0), 2) AS fixed_night_cost,
    ROUND(COALESCE(o.total_variable_cm, 0) - COALESCE(f.fixed_night_cost, 0), 2) AS net_night_cm,
    ROUND(
        (COALESCE(o.total_variable_cm, 0) - COALESCE(f.fixed_night_cost, 0))
        / NULLIF(o.night_orders, 0),
        2
    ) AS net_cm_per_night_order
FROM night_orders o
FULL OUTER JOIN night_fixed f ON o.city_clean = f.city_clean
ORDER BY net_cm_per_night_order ASC;

-- Q8: Night repeat rate (users with >= 2 night orders post-launch)
WITH u AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_orders
    WHERE since_launch = TRUE AND hour_band = 'Night'
    GROUP BY 1
)
SELECT
    COUNT(*) AS night_users,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_users,
    ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END), 2) AS repeat_rate_pct
FROM u;

-- Q9: Refund audit after stripping '-R' suffix (matched orders + overall post-launch GMV %)
WITH ref AS (
    SELECT
        REGEXP_REPLACE(order_id, '-R$', '') AS base_id,
        SUM(ABS(gmv)) AS ref_gmv
    FROM raw_orders
    WHERE UPPER(TRIM(status)) = 'REFUNDED' OR gmv < 0
    GROUP BY 1
)
SELECT
    o.hour_band,
    COUNT(*) AS matched_orders,
    ROUND(SUM(r.ref_gmv), 2) AS matched_refund_gmv,
    ROUND(SUM(o.gmv), 2) AS matched_order_gmv,
    ROUND(100.0 * SUM(r.ref_gmv) / NULLIF(SUM(o.gmv), 0), 2) AS refund_pct_of_matched_gmv
FROM clean_orders o
JOIN ref r ON o.order_id = r.base_id
WHERE o.since_launch = TRUE
GROUP BY 1
ORDER BY 1;

-- Q10: Duplicate non-refund order_id rows in raw_orders
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_non_refund_rows
FROM raw_orders
WHERE UPPER(TRIM(status)) <> 'REFUNDED' AND gmv >= 0;

-- Q11: Raw UTC rows check (run on all_varchar=true CSV read)
-- SELECT COUNT(*) FILTER (WHERE created_at LIKE '%Z' OR created_at LIKE '%+00:00%' OR created_at LIKE '%+0000%') AS raw_utc_rows
-- FROM read_csv_auto('data/orders.csv', header=true, all_varchar=true);

-- Q12: Experiment ITT night orders per assigned user (0-order users retained)
SELECT
    ea.experiment_group,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    ROUND(COUNT(o.order_id) * 1.0 / COUNT(DISTINCT ea.customer_id), 4) AS night_orders_per_user
FROM experiment_assignment ea
LEFT JOIN clean_orders o
    ON ea.customer_id = o.customer_id
   AND o.since_launch = TRUE
   AND o.hour_band = 'Night'
GROUP BY 1
ORDER BY 1;