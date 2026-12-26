import duckdb
import pandas as pd
from config import (
    DATA_DIR,
    OUT_DIR,
    GROSS_MARGIN_ON_GOODS,
    PACKAGING_COST_PER_ORDER,
    NIGHT_STORE_COST_PER_NIGHT,
)

con = duckdb.connect(str(OUT_DIR / "zippto.duckdb"))

# --- Fix Q11: Read created_at as RAW VARCHAR so DuckDB doesn't normalize UTC offsets ---
orders_csv = (DATA_DIR / "orders.csv").as_posix()
q11_utc = con.execute(f"""
    SELECT
        COUNT(*) FILTER (
            WHERE created_at LIKE '%Z'
               OR created_at LIKE '%+00:00%'
               OR created_at LIKE '%+0000%'
        ) AS raw_utc_rows,
        COUNT(*) FILTER (WHERE created_at LIKE '%+05:30%') AS raw_ist_rows,
        COUNT(*) AS total_raw_rows
    FROM read_csv_auto('{orders_csv}', header=true, all_varchar=true);
""").fetchdf()
print("--- Q11 REAL RAW UTC CHECK ---")
print(q11_utc.to_string(index=False))

# Also print 3 sample UTC-stamped rows so you can verify visually
print("\nSample raw timestamp suffixes:")
print(con.execute(f"""
    SELECT RIGHT(created_at, 6) AS suffix, COUNT(*) AS cnt
    FROM read_csv_auto('{orders_csv}', header=true, all_varchar=true)
    GROUP BY suffix
    ORDER BY cnt DESC;
""").fetchdf().to_string(index=False))

# --- Build order-level economics table ---
con.execute(f"""
CREATE OR REPLACE TABLE order_economics AS
SELECT
    o.*,
    e.experiment_group,
    r.rider_cost_per_order AS rider_cost,
    {PACKAGING_COST_PER_ORDER} AS packaging_cost,
    ({GROSS_MARGIN_ON_GOODS} * (o.gmv - COALESCE(o.discount, 0.0)) + COALESCE(o.delivery_fee, 0.0)) AS net_revenue,
    ({GROSS_MARGIN_ON_GOODS} * (o.gmv - COALESCE(o.discount, 0.0)) + COALESCE(o.delivery_fee, 0.0))
        - r.rider_cost_per_order
        - {PACKAGING_COST_PER_ORDER} AS variable_cm
FROM clean_orders o
LEFT JOIN raw_cost_rider_by_hour r
    ON o.hour_ist = r.hour
LEFT JOIN raw_experiment_assignment e
    ON o.customer_id = e.customer_id;
""")

# --- Complete store x night spine since launch (catches 0-order store-nights) ---
con.execute(f"""
CREATE OR REPLACE TABLE night_store_spine AS
WITH bounds AS (
    SELECT
        DATE '2026-09-28' AS start_dt,
        MAX(order_date_ist) AS end_dt
    FROM clean_orders
)
SELECT
    s.store_id,
    CASE
        WHEN LOWER(TRIM(s.city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
        WHEN LOWER(TRIM(s.city)) IN ('mumbai', 'bombay', 'bom') THEN 'Mumbai'
        WHEN LOWER(TRIM(s.city)) IN ('gurugram', 'gurgaon', 'ggn') THEN 'Gurugram'
        WHEN LOWER(TRIM(s.city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
        ELSE TRIM(s.city)
    END AS city_clean,
    CAST(d AS DATE) AS night_date,
    {NIGHT_STORE_COST_PER_NIGHT} AS fixed_night_cost
FROM raw_stores s, bounds,
     generate_series(bounds.start_dt, bounds.end_dt, INTERVAL 1 DAY) t(d)
WHERE s.night_enabled = TRUE;
""")

# --- Run all 12 Business Questions ---
q_map = {
    "Q1_delivered_orders_16w": """
        SELECT COUNT(*) AS value FROM clean_orders;
    """,
    "Q2_net_gmv_by_city_since_launch": """
        SELECT
            city_clean AS city,
            ROUND(SUM(gmv - refunded_gmv), 2) AS net_gmv,
            RANK() OVER (ORDER BY SUM(gmv - refunded_gmv) DESC) AS city_rank
        FROM clean_orders
        WHERE since_launch = TRUE
        GROUP BY city_clean
        ORDER BY net_gmv DESC;
    """,
    "Q3_night_order_share_pct": """
        SELECT
            ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
        FROM clean_orders
        WHERE since_launch = TRUE;
    """,
    "Q4_aov_night_vs_day": """
        SELECT
            hour_band,
            COUNT(*) AS orders,
            ROUND(AVG(gmv), 2) AS aov_gmv
        FROM clean_orders
        WHERE since_launch = TRUE
        GROUP BY hour_band
        ORDER BY hour_band;
    """,
    "Q5_ontime_pct": """
        SELECT
            hour_band,
            ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct
        FROM clean_orders
        WHERE since_launch = TRUE
        GROUP BY hour_band
        ORDER BY hour_band;
    """,
    "Q6_cm_per_order_night_vs_day": """
        WITH ord AS (
            SELECT
                hour_band,
                COUNT(*) AS orders,
                SUM(variable_cm) AS total_variable_cm
            FROM order_economics
            WHERE since_launch = TRUE
            GROUP BY hour_band
        ),
        fixed AS (
            SELECT SUM(fixed_night_cost) AS total_night_store_cost
            FROM night_store_spine
        )
        SELECT
            o.hour_band,
            o.orders,
            ROUND(o.total_variable_cm, 2) AS total_variable_cm,
            CASE WHEN o.hour_band = 'Night' THEN f.total_night_store_cost ELSE 0.0 END AS total_fixed_cost,
            ROUND(
                (o.total_variable_cm - CASE WHEN o.hour_band = 'Night' THEN f.total_night_store_cost ELSE 0.0 END) / o.orders,
                2
            ) AS cm_per_order
        FROM ord o
        CROSS JOIN fixed f
        ORDER BY o.hour_band;
    """,
    "Q7_cm_per_night_order_by_city": """
        WITH city_ord AS (
            SELECT
                city_clean,
                COUNT(*) AS night_orders,
                SUM(variable_cm) AS total_variable_cm
            FROM order_economics
            WHERE since_launch = TRUE
              AND hour_band = 'Night'
            GROUP BY city_clean
        ),
        city_fixed AS (
            SELECT
                city_clean,
                COUNT(*) AS store_nights,
                SUM(fixed_night_cost) AS total_fixed_cost
            FROM night_store_spine
            GROUP BY city_clean
        )
        SELECT
            f.city_clean AS city,
            f.store_nights,
            COALESCE(o.night_orders, 0) AS night_orders,
            ROUND(COALESCE(o.total_variable_cm, 0), 2) AS total_variable_cm,
            f.total_fixed_cost,
            ROUND((COALESCE(o.total_variable_cm, 0) - f.total_fixed_cost) / NULLIF(o.night_orders, 0), 2) AS cm_per_night_order
        FROM city_fixed f
        LEFT JOIN city_ord o ON f.city_clean = o.city_clean
        ORDER BY cm_per_night_order ASC;
    """,
    "Q8_night_repeat_rate": """
        WITH u AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM clean_orders
            WHERE since_launch = TRUE
              AND hour_band = 'Night'
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS night_customers,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
        FROM u;
    """,
    "Q9_refund_rate_pct": """
        SELECT
            hour_band,
            ROUND(SUM(refunded_gmv), 2) AS total_refunded_gmv,
            ROUND(SUM(gmv), 2) AS total_gmv,
            ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_pct
        FROM clean_orders
        WHERE since_launch = TRUE
        GROUP BY hour_band
        ORDER BY hour_band;
    """,
    "Q10_duplicate_order_rows_removed": """
        SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicates_removed
        FROM raw_orders
        WHERE UPPER(TRIM(COALESCE(status, ''))) <> 'REFUNDED'
          AND COALESCE(gmv, 0) >= 0;
    """,
    "Q12_experiment_night_orders_per_user": """
        WITH g AS (
            SELECT
                e.experiment_group,
                COUNT(DISTINCT e.customer_id) AS assigned_users,
                COUNT(o.order_id) AS night_orders,
                1.0 * COUNT(o.order_id) / COUNT(DISTINCT e.customer_id) AS night_orders_per_user
            FROM raw_experiment_assignment e
            LEFT JOIN clean_orders o
                ON e.customer_id = o.customer_id
               AND o.since_launch = TRUE
               AND o.hour_band = 'Night'
            GROUP BY e.experiment_group
        )
        SELECT
            experiment_group,
            assigned_users,
            night_orders,
            ROUND(night_orders_per_user, 4) AS night_orders_per_user,
            ROUND(
                100.0 * (
                    MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
                    - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
                ) / NULLIF(MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (), 0),
                2
            ) AS pct_lift_vs_control
        FROM g
        ORDER BY experiment_group;
    """,
}

for name, sql in q_map.items():
    print(f"\n=== {name} ===")
    df = con.execute(sql).fetchdf()
    print(df.to_string(index=False))

# Export parquet for Streamlit dashboard
con.execute(f"COPY order_economics TO '{(OUT_DIR / 'clean_orders.parquet').as_posix()}' (FORMAT PARQUET);")
con.execute(f"COPY night_store_spine TO '{(OUT_DIR / 'night_store_spine.parquet').as_posix()}' (FORMAT PARQUET);")
print("\nExported outputs/clean_orders.parquet and outputs/night_store_spine.parquet")