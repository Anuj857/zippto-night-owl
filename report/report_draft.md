# Zippto Night Owl: Data Analysis Report

## 1. Data Quality & Reconciliation (M1)
Raw `orders.csv` contained **340,249 rows** over 16 weeks (from 3 August 2026). All audit counts were logged prior to cleaning for full reproducibility.

| Stage / Data Issue | Count | Fix Applied |
| :--- | :---: | :--- |
| Raw order rows | 340,249 | Loaded untouched into `raw_orders` |
| UTC-stamped raw rows (`Z` suffix) | 102,224 | Detected via `all_varchar=true` text check; converted to `Asia/Kolkata` (+05:30) before launch/hour flags |
| Duplicate non-refund `order_id` rows | 3,579 | Deduplicated keeping latest timestamp per `order_id` |
| Refund rows (`REFUNDED`, negative GMV) | 10,128 | Separated prior to order deduplication (`-R` suffix IDs) |
| City spelling variants | 13 | Standardized to Bengaluru, Mumbai, Gurugram, Hyderabad |
| Cancelled / non-delivered rows | 8,793 | Excluded `is_test = TRUE` and kept `status = 'DELIVERED'` |
| **Clean delivered orders (16 weeks)** | **316,981** | **173,726 since launch** (29,343 Night, 144,383 Day) |

## 2. Unit Economics Waterfall (M2)
Formula from `cost_sheet.json`:
- **Net Revenue** = `0.22 × (GMV - Discount) + Delivery Fee`
- **Variable CM** = `Net Revenue - Rider Cost (by hour) - ₹7.00`
- **Night Fixed Cost** = `₹2,300` per night-enabled store-night from `2026-09-28` onwards (including zero-order store-nights)

| Window (Since Launch) | Orders | Variable CM | Fixed Store Cost | Net CM / Order |
| :--- | :---: | :---: | :---: | :---: |
| **Day** | 144,383 | ₹1,40,30,313.76 | ₹0.00 | **+₹97.17** |
| **Night** | 29,343 | ₹14,29,286.57 | ₹20,60,800.00 | **-₹21.52** |

City-level night CM / order:
- **Hyderabad:** **-₹52.14** (5,061 orders, ₹5,15,200 fixed cost)
- **Gurugram:** **-₹50.65** (5,239 orders, ₹5,15,200 fixed cost)
- **Mumbai:** **-₹9.41** (8,973 orders, ₹5,15,200 fixed cost)
- **Bengaluru:** **-₹1.77** (10,070 orders, ₹5,15,200 fixed cost)

## 3. The 12 Business Questions (M3)

| # | Business Question | Answer | SQL / Verification Method |
| :---: | :--- | :--- | :--- |
| **Q1** | Delivered orders (16 weeks) | **316,981** | `SELECT COUNT(*) FROM clean_orders;` |
| **Q2** | Net GMV by city (ranked) | 1. Bengaluru (₹3,27,68,928.70)<br>2. Mumbai (₹2,97,50,190.00)<br>3. Gurugram (₹1,73,51,666.92)<br>4. Hyderabad (₹1,71,33,019.82) | `SELECT city_clean, SUM(gmv - refunded_gmv) AS net_gmv FROM clean_orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;` |
| **Q3** | Night order share (since launch) | **16.89%** (29,343 / 173,726) | `SELECT ROUND(100.0 * AVG(CASE WHEN hour_band='Night' THEN 1.0 ELSE 0.0 END), 2) FROM clean_orders WHERE since_launch;` |
| **Q4** | Average Order Value (GMV) | Night **₹475.08** · Day **₹575.30** | `SELECT hour_band, ROUND(AVG(gmv), 2) FROM clean_orders WHERE since_launch GROUP BY 1;` |
| **Q5** | On-time delivery % | Night **80.31%** · Day **66.58%** | `SELECT hour_band, ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) FROM clean_orders WHERE since_launch GROUP BY 1;` |
| **Q6** | CM per order (Night vs Day) | Night **-₹21.52** · Day **+₹97.17** | Variable CM minus `night_store_spine` fixed cost (`sql/queries.sql`: `Q6_cm_per_order_night_vs_day`) |
| **Q7** | Most negative city (Night CM/order) | **Hyderabad (-₹52.14)** | City night CM query ordered by `cm_per_night_order ASC LIMIT 1` |
| **Q8** | Night repeat rate (2+ orders) | **85.72%** (7,687 / 8,968 users) | `WITH u AS (SELECT customer_id, COUNT(*) c FROM clean_orders WHERE since_launch AND hour_band='Night' GROUP BY 1) SELECT ROUND(100.0 * AVG(CASE WHEN c>=2 THEN 1.0 ELSE 0.0 END), 2) FROM u;` |
| **Q9** | Post-launch refund rate (% GMV) | **1.98%** overall (₹19,21,877.97 / ₹9,70,03,805.44; **5,677** matched orders after stripping `-R`: 4,320 Day / 1,357 Night; 60.66% Night / 60.98% Day among matched rows) | `REGEXP_REPLACE(order_id, '-R$', '')` on refund rows before joining to `clean_orders` (`src/q9_refund_check.py`) |
| **Q10** | Duplicate order rows removed | **3,579** | `SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE status <> 'REFUNDED' AND gmv >= 0;` |
| **Q11** | Raw UTC rows | **102,224** | Raw CSV text check (`all_varchar=true`) counting `created_at` rows ending in `Z` / `+00:00` |
| **Q12** | Experiment (orders/user & lift) | Control **0.6501**, Free **0.7467**, Lift **+14.85%** | `LEFT JOIN clean_orders` onto `experiment_assignment` (0-order users kept in denominator) |

## 4. Experiment Readout (M4)
- **Randomization & Balance:** SRM test passed (`chi2 = 0.9147`, `p = 0.3389`; `20,902` control vs `21,098` free delivery).
- **ITT Effects & 95% CIs:**
  - Conversion: **+1.67%** (`21.53%` vs `21.18%`, `p = 0.377`, not significant)
  - Night orders / user: **+14.85%** (95% CI `[+0.0670, +0.1262]`, `p < 0.0001`)
  - Variable CM / user: **-30.96%** (**-₹12.48/user**, 95% CI `[-14.16, -10.80]`, `p < 0.0001`)
- **Novelty Decay:** Weekly lift dropped from **+36.52%** (`2026-09-28`) to **-0.12%** (`2026-11-16`).

## 5. AI Judgment (M7)
- **Where AI helped:** DuckDB setup boilerplate, zero-order `night_store_spine` scaffolding, and Welch/SRM statistical test code.
- **How it was verified:** Inspected raw `created_at` suffixes with `all_varchar=true`, reconciled row counts before/after cleaning, and tracked weekly lift decay.
- **Where AI was wrong:** Early SQL joined refunds directly on `order_id` against delivered orders and returned `0.0%` for Q9; checking raw `REFUNDED` rows revealed the `-R` suffix (`O0306630-R`), correcting the overall post-launch refund rate to **1.98%**.

## 6. Bonus Checks
- **Daytime Halo:** Night buyers averaged **3.439** daytime orders post-launch vs **3.437** for non-night buyers (**+0.002**).
- **4-Week Demand Baseline:** Linear trend projects **3,436 → 3,384 → 3,332 → 3,281** weekly night orders (baseline estimate only; longer seasonal history required).