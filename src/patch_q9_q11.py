import duckdb
from config import DATA_DIR, OUT_DIR

con = duckdb.connect(str(OUT_DIR / "zippto.duckdb"))
orders_csv = (DATA_DIR / "orders.csv").as_posix()

# Q11: exact raw UTC count from CSV text
print(con.execute(f"""
    SELECT
        COUNT(*) FILTER (
            WHERE created_at LIKE '%Z'
               OR created_at LIKE '%+00:00%'
               OR created_at LIKE '%+0000%'
        ) AS raw_utc_rows,
        COUNT(*) AS total_raw_rows
    FROM read_csv_auto('{orders_csv}', header=true, all_varchar=true);
""").fetchdf().to_string(index=False))

# Check whether REFUNDED order_ids overlap with DELIVERED order_ids
print("\nREFUNDED vs DELIVERED overlap:")
print(con.execute("""
    WITH ref AS (
        SELECT DISTINCT order_id, SUM(ABS(gmv)) AS refund_gmv
        FROM raw_orders
        WHERE UPPER(TRIM(status)) = 'REFUNDED' OR gmv < 0
        GROUP BY order_id
    ),
    deliv AS (
        SELECT DISTINCT order_id, hour_band, since_launch, gmv
        FROM clean_orders
    )
    SELECT
        COUNT(*) AS matched_orders,
        SUM(ref.refund_gmv) AS matched_refund_gmv
    FROM ref
    JOIN deliv ON ref.order_id = deliv.order_id;
""").fetchdf().to_string(index=False))

print("\nSample REFUNDED rows:")
print(con.execute("""
    SELECT * FROM raw_orders WHERE UPPER(TRIM(status)) = 'REFUNDED' LIMIT 5;
""").fetchdf().to_string(index=False))