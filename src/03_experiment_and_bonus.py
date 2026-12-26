import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from config import OUT_DIR

con = duckdb.connect(str(OUT_DIR / "zippto.duckdb"))

# 1. SRM Check (50/50 randomization)
srm = con.execute("""
    SELECT experiment_group, COUNT(*) AS n
    FROM raw_experiment_assignment
    GROUP BY experiment_group
    ORDER BY experiment_group;
""").fetchdf()
chi2, p_srm = stats.chisquare(srm["n"])
print("=== M4.1 SRM CHECK ===")
print(srm.to_string(index=False))
print(f"chi2={chi2:.4f}, p={p_srm:.4f}")

# 2. User-level ITT metrics since launch (0-order assigned users kept in denominator)
user_df = con.execute("""
    WITH night_ord AS (
        SELECT
            customer_id,
            COUNT(*) AS night_orders,
            SUM(gmv) AS night_gmv,
            SUM(variable_cm) AS night_var_cm
        FROM order_economics
        WHERE since_launch = TRUE AND hour_band = 'Night'
        GROUP BY customer_id
    )
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(n.night_orders, 0) AS night_orders,
        CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 1 ELSE 0 END AS converted,
        COALESCE(n.night_gmv, 0.0) AS night_gmv,
        COALESCE(n.night_var_cm, 0.0) AS night_var_cm
    FROM raw_experiment_assignment e
    LEFT JOIN night_ord n ON e.customer_id = n.customer_id;
""").fetchdf()

print("\n=== M4.2 ITT EFFECTS (FREE_DELIVERY VS CONTROL) ===")
rows = []
for metric in ["converted", "night_orders", "night_var_cm"]:
    a = user_df.loc[user_df["experiment_group"] == "free_delivery", metric].to_numpy(dtype=float)
    b = user_df.loc[user_df["experiment_group"] == "control", metric].to_numpy(dtype=float)
    diff = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    lift_pct = 100.0 * diff / b.mean() if b.mean() else np.nan
    rows.append({
        "metric": metric,
        "free_mean": round(a.mean(), 4),
        "ctrl_mean": round(b.mean(), 4),
        "diff": round(diff, 4),
        "ci95_low": round(ci_low, 4),
        "ci95_high": round(ci_high, 4),
        "lift_pct": round(lift_pct, 2),
        "p_value": round(p_val, 6),
    })
itt_df = pd.DataFrame(rows)
print(itt_df.to_string(index=False))
itt_df.to_csv(OUT_DIR / "m4_itt_summary.csv", index=False)

# 3. Novelty check: weekly lift (orders per assigned user)
weekly = con.execute("""
    WITH users_grp AS (
        SELECT experiment_group, COUNT(*) AS n_users
        FROM raw_experiment_assignment
        GROUP BY experiment_group
    ),
    wk AS (
        SELECT
            CAST(DATE_TRUNC('week', o.order_ts_ist) AS DATE) AS week_start,
            e.experiment_group,
            COUNT(*) AS night_orders
        FROM order_economics o
        JOIN raw_experiment_assignment e ON o.customer_id = e.customer_id
        WHERE o.since_launch = TRUE AND o.hour_band = 'Night'
        GROUP BY 1, 2
    )
    SELECT
        wk.week_start,
        wk.experiment_group,
        ROUND(1.0 * wk.night_orders / u.n_users, 4) AS orders_per_user
    FROM wk
    JOIN users_grp u ON wk.experiment_group = u.experiment_group
    ORDER BY 1, 2;
""").fetchdf()
piv = weekly.pivot(index="week_start", columns="experiment_group", values="orders_per_user").dropna()
piv["lift_pct"] = 100.0 * (piv["free_delivery"] - piv["control"]) / piv["control"]
print("\n=== M4.3 WEEKLY NOVELTY CHECK ===")
print(piv.round(4).to_string())
piv.to_csv(OUT_DIR / "m4_weekly_lift.csv")

# 4. Bonus A: Daytime halo check (do night buyers order more during the day post-launch?)
halo = con.execute("""
    WITH night_buyers AS (
        SELECT DISTINCT customer_id
        FROM clean_orders
        WHERE since_launch = TRUE AND hour_band = 'Night'
    ),
    day_post AS (
        SELECT customer_id, COUNT(*) AS day_orders
        FROM clean_orders
        WHERE since_launch = TRUE AND hour_band = 'Day'
        GROUP BY customer_id
    )
    SELECT
        CASE WHEN nb.customer_id IS NOT NULL THEN 'night_buyer' ELSE 'non_night_buyer' END AS segment,
        COUNT(*) AS customers,
        ROUND(AVG(COALESCE(dp.day_orders, 0)), 3) AS avg_day_orders_post_launch
    FROM raw_customers c
    LEFT JOIN night_buyers nb ON c.customer_id = nb.customer_id
    LEFT JOIN day_post dp ON c.customer_id = dp.customer_id
    GROUP BY 1;
""").fetchdf()
print("\n=== BONUS: DAYTIME HALO CHECK ===")
print(halo.to_string(index=False))

# 5. Bonus B: Simple 4-week night order trend baseline
wk_total = con.execute("""
    SELECT
        CAST(DATE_TRUNC('week', order_ts_ist) AS DATE) AS week_start,
        COUNT(*) AS night_orders
    FROM clean_orders
    WHERE since_launch = TRUE AND hour_band = 'Night'
    GROUP BY 1
    ORDER BY 1;
""").fetchdf()
if len(wk_total) >= 2:
    x = np.arange(len(wk_total))
    slope, intercept = np.polyfit(x, wk_total["night_orders"], 1)
    future_x = np.arange(len(wk_total), len(wk_total) + 4)
    forecast = pd.DataFrame({
        "future_week_idx": np.arange(1, 5),
        "baseline_linear_forecast": np.round(intercept + slope * future_x, 0),
    })
    print("\n=== BONUS: 4-WEEK BASELINE FORECAST ===")
    print(forecast.to_string(index=False))