import duckdb
from config import DATA_DIR, OUT_DIR

con = duckdb.connect(str(OUT_DIR / "zippto.duckdb"))

tables = [
    "orders", "customers", "stores", "riders",
    "experiment_assignment", "cost_rider_by_hour"
]

for name in tables:
    path = DATA_DIR / f"{name}.csv"
    con.execute(f"""
        CREATE OR REPLACE TABLE raw_{name} AS
        SELECT * FROM read_csv_auto('{path.as_posix()}', header=true);
    """)
    cnt = con.execute(f"SELECT COUNT(*) FROM raw_{name}").fetchone()[0]
    cols = con.execute(f"DESCRIBE raw_{name}").fetchdf()["column_name"].tolist()
    print(f"{name} ({cnt:,} rows): {cols}")

print("\nSample orders rows:")
print(con.execute("SELECT * FROM raw_orders LIMIT 5").fetchdf().to_string(index=False))