import duckdb
from config import OUT_DIR, LAUNCH_TS_IST

con = duckdb.connect(str(OUT_DIR / "zippto.duckdb"))

print("--- 1. RAW DIAGNOSTICS ---")
print(con.execute("""
    SELECT status, COUNT(*) AS cnt
    FROM raw_orders
    GROUP BY status
    ORDER BY cnt DESC
""").fetchdf().to_string(index=False))

print("\n--- SOURCE SYSTEM ---")
print(con.execute("""
    SELECT source_system, COUNT(*) AS cnt
    FROM raw_orders
    GROUP BY source_system
    ORDER BY cnt DESC
""").fetchdf().to_string(index=False))

print("\n--- RAW CITY SPELLINGS ---")
print(con.execute("""
    SELECT '>' || COALESCE(city, 'NULL') || '<' AS raw_city, COUNT(*) AS cnt
    FROM raw_orders
    GROUP BY city
    ORDER BY cnt DESC
""").fetchdf().to_string(index=False))

# Check how UTC is stamped in created_at (Z or +00:00)
raw_utc_rows = con.execute("""
    SELECT COUNT(*)
    FROM raw_orders
    WHERE CAST(created_at AS VARCHAR) LIKE '%Z'
       OR CAST(created_at AS VARCHAR) LIKE '%+00:00%'
       OR CAST(created_at AS VARCHAR) LIKE '%+00%'
       OR UPPER(TRIM(COALESCE(source_system, ''))) LIKE '%UTC%'
""").fetchone()[0]
print(f"\nQ11 check (UTC rows in raw_orders): {raw_utc_rows:,}")

# 2. Separate refund rows (linked by order_id)
con.execute("""
CREATE OR REPLACE TABLE clean_refunds AS
SELECT
    order_id,
    SUM(ABS(gmv)) AS refunded_gmv,
    COUNT(*) AS refund_rows
FROM raw_orders
WHERE UPPER(TRIM(COALESCE(status, ''))) = 'REFUNDED' OR gmv < 0
GROUP BY order_id;
""")

# 3. Duplicate count on non-refund rows (Q10)
dup_removed = con.execute("""
    SELECT COUNT(*) - COUNT(DISTINCT order_id)
    FROM raw_orders
    WHERE UPPER(TRIM(COALESCE(status, ''))) <> 'REFUNDED'
      AND COALESCE(gmv, 0) >= 0
""").fetchone()[0]
print(f"Q10 check (duplicate non-refund order rows): {dup_removed:,}")

# 4. Build clean_orders (IST, deduplicated, city fixed, no test orders, delivered only)
con.execute(f"""
CREATE OR REPLACE TABLE clean_orders AS
WITH non_refund AS (
    SELECT
        *,
        -- Convert offset-aware timestamp string to IST naive timestamp
        (CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata') AS order_ts_ist,
        CASE
            WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
            WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay', 'bom') THEN 'Mumbai'
            WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon', 'ggn') THEN 'Gurugram'
            WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
            WHEN LOWER(TRIM(city)) IN ('delhi', 'new delhi', 'delhi ncr', 'ncr') THEN 'Delhi NCR'
            ELSE TRIM(city)
        END AS city_clean
    FROM raw_orders
    WHERE UPPER(TRIM(COALESCE(status, ''))) <> 'REFUNDED'
      AND COALESCE(gmv, 0) >= 0
),
deduped AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY order_ts_ist DESC NULLS LAST
        ) AS rn
    FROM non_refund
)
SELECT
    d.order_id,
    d.customer_id,
    d.store_id,
    d.rider_id,
    d.city_clean,
    d.order_ts_ist,
    DATE(d.order_ts_ist) AS order_date_ist,
    EXTRACT(HOUR FROM d.order_ts_ist)::INT AS hour_ist,
    CAST(DATE_TRUNC('week', d.order_ts_ist) AS DATE) AS week_start_ist,
    CASE
        WHEN EXTRACT(HOUR FROM d.order_ts_ist) >= 0
         AND EXTRACT(HOUR FROM d.order_ts_ist) < 4 THEN 'Night'
        ELSE 'Day'
    END AS hour_band,
    (d.order_ts_ist >= TIMESTAMP '{LAUNCH_TS_IST}') AS since_launch,
    d.source_system,
    d.gmv,
    d.discount,
    d.delivery_fee,
    d.promo_code,
    d.promised_minutes,
    d.delivered_minutes,
    COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv
FROM deduped d
LEFT JOIN clean_refunds r ON d.order_id = r.order_id
WHERE d.rn = 1
  AND COALESCE(d.is_test, FALSE) = FALSE
  AND UPPER(TRIM(COALESCE(d.status, ''))) = 'DELIVERED';
""")

# 5. M1 Reconciliation table
recon = con.execute("""
    SELECT '1_raw_orders_total' AS step, COUNT(*) AS row_count FROM raw_orders
    UNION ALL
    SELECT '2_refund_rows_separated', COUNT(*) FROM raw_orders
      WHERE UPPER(TRIM(COALESCE(status, ''))) = 'REFUNDED' OR gmv < 0
    UNION ALL
    SELECT '3_clean_delivered_all_16w', COUNT(*) FROM clean_orders
    UNION ALL
    SELECT '4_clean_delivered_since_launch', COUNT(*) FROM clean_orders WHERE since_launch = TRUE
    UNION ALL
    SELECT '5_clean_delivered_night_since_launch', COUNT(*) FROM clean_orders
      WHERE since_launch = TRUE AND hour_band = 'Night'
""").fetchdf()
recon.to_csv(OUT_DIR / "m1_reconciliation.csv", index=False)
print("\n--- M1 RECONCILIATION ---")
print(recon.to_string(index=False))