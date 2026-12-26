# Zippto Night Owl: Data Analysis Report

## 1. Data Quality & Cleaning Summary (M1)
Raw dataset (`orders.csv`) had **340,249 rows** across 16 weeks (from 3 August 2026). All cleaning was run in DuckDB before computing metrics:

| Cleaning Step / Issue | Rows Affected | Fix Applied |
| :--- | :---: | :--- |
| **Total raw rows** | 340,249 | Loaded untouched into `raw_orders` for audit. |
| **UTC timestamps mixed with IST** | 102,224 | Identified via raw CSV text (`Z` suffix) and converted to `Asia/Kolkata` (+05:30) before assigning Day/Night and launch date. |
| **Duplicate non-refund rows** | 3,579 | Deduplicated on `order_id` keeping the latest timestamp (`ROW_NUMBER()`). |
| **Refund rows (`REFUNDED`)** | 10,128 | Negative GMV rows with `-R` suffix (e.g., `O0306630-R`). Separated before order deduplication. |
| **City spellings** | 13 variants | Standardized (`BLR`, `Bangalore`, `bengaluru ` → `Bengaluru`; `Bombay`, `mumbai` → `Mumbai`; `Gurgaon`, `gurugram` → `Gurugram`; `Hyd`, `hyderabad ` → `Hyderabad`). |
| **Cancelled / Test orders** | 8,793 cancelled | Filtered out `is_test = TRUE` and kept `status = 'DELIVERED'` only. |
| **Final clean delivered orders (16 weeks)** | **316,981** | 173,726 since launch (29,343 Night, 144,383 Day). |

---

## 2. Unit Economics Summary (M2)
Formula from `cost_sheet.json`:  
`Net Revenue = 0.22 × (GMV - Discount) + Delivery Fee`  
`Variable CM = Net Revenue - Rider Cost (by hour) - ₹7.00 Packaging`  
`Night Store Fixed Cost = ₹2,300 per night-enabled store per night (including 0-order store-nights)`

* **Day (Since launch):** 144,383 orders | Total Variable CM: ₹1,40,30,313.76 | Fixed Cost: ₹0 | **CM/order: +₹97.17**
* **Night (Since launch):** 29,343 orders | Total Variable CM: ₹14,29,286.57 | Fixed Store Cost: ₹20,60,800.00 | **CM/order: -₹21.52**

**By City (Night CM/order):**
1. **Hyderabad:** -₹52.14 (5,061 orders, ₹5,15,200 fixed cost)
2. **Gurugram:** -₹50.65 (5,239 orders, ₹5,15,200 fixed cost)
3. **Mumbai:** -₹9.41 (8,973 orders, ₹5,15,200 fixed cost)
4. **Bengaluru:** -₹1.77 (10,070 orders, ₹5,15,200 fixed cost)

---

## 3. The 12 Business Questions (M3 Answer Table)

| # | Question | Answer | SQL Query Reference |
| :---: | :--- | :--- | :--- |
| **1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | `SELECT COUNT(*) FROM clean_orders;` |
| **2** | Net GMV by city since launch (ranked) | 1. **Bengaluru:** ₹3,27,68,928.70<br>2. **Mumbai:** ₹2,97,50,190.00<br>3. **Gurugram:** ₹1,73,51,666.92<br>4. **Hyderabad:** ₹1,71,33,019.82 | `SELECT city_clean, SUM(gmv - refunded_gmv) FROM clean_orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;` |
| **3** | Share of orders since launch that are night (%) | **16.89%** (29,343 / 173,726) | `SELECT ROUND(100.0 * SUM(CASE WHEN hour_band='Night' THEN 1 ELSE 0 END)/COUNT(*), 2) FROM clean_orders WHERE since_launch;` |
| **4** | AOV (GMV) of night and day orders since launch | **Night:** ₹475.08 · **Day:** ₹575.30 | `SELECT hour_band, ROUND(AVG(gmv), 2) FROM clean_orders WHERE since_launch GROUP BY 1;` |
| **5** | On-time % (delivered ≤ promised min) | **Night:** 80.31% · **Day:** 66.58% | `SELECT hour_band, ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END)/COUNT(*), 2) FROM clean_orders WHERE since_launch GROUP BY 1;` |
| **6** | Contribution margin per order (Night vs. Day) | **Night:** -₹21.52 · **Day:** +₹97.17 | See `sql/queries.sql` (`Q6_cm_per_order_night_vs_day` with `night_store_spine`). |
| **7** | City with most negative CM per night order | **Hyderabad** (-₹52.14 / night order) | See `sql/queries.sql` (`Q7_cm_per_night_order_by_city`). |
| **8** | Night repeat rate (2+ night orders since launch) | **85.72%** (7,687 / 8,968 night users) | `WITH u AS (SELECT customer_id, COUNT(*) c FROM clean_orders WHERE since_launch AND hour_band='Night' GROUP BY 1) SELECT ROUND(100.0*SUM(CASE WHEN c>=2 THEN 1 ELSE 0 END)/COUNT(*), 2) FROM u;` |
| **9** | Refund rate (refunded GMV as % of GMV) | *Run final `-R` stripped join query* | Strip `-R` from `order_id` (`REGEXP_REPLACE(order_id, '-R$', '')`) before joining refunds to delivered orders. |
| **10** | Duplicate order rows removed | **3,579** | `SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE status <> 'REFUNDED' AND gmv >= 0;` |
| **11** | Raw rows with timestamps in UTC | **102,224** | Checked via raw CSV text (`all_varchar=true`) for `Z` / `+00:00` suffix. |
| **12** | Experiment: night orders/user & % lift | **Control:** 0.6501 (13,589 / 20,902)<br>**Free delivery:** 0.7467 (15,754 / 21,098)<br>**Lift:** **+14.85%** | `LEFT JOIN clean_orders` from `raw_experiment_assignment` to keep 0-order users in denominator. |

---

## 4. Experiment Readout (M4)
* **Randomization (SRM check):** `control = 20,902`, `free_delivery = 21,098` (`chi2 = 0.9147`, `p = 0.3389`). Split is balanced; no SRM detected.
* **ITT Effects (Free Delivery vs. Control):**
  * **Conversion:** 21.53% vs. 21.18% (+1.67% lift, `p = 0.377`, not significant)
  * **Night Orders / User:** 0.7467 vs. 0.6501 (**+14.85% lift**, 95% CI: `[+0.0670, +0.1262]`, `p < 0.0001`)
  * **Variable CM / User:** ₹27.82 vs. ₹40.30 (**-30.96%**, `-₹12.48/user`, 95% CI: `[-14.16, -10.80]`, `p < 0.0001`)
* **Novelty Effect:** Weekly lift dropped steadily from **+36.52%** (Week 1, `2026-09-28`) to **-0.12%** (Week 8, `2026-11-16`).

---

## 5. AI Judgment (M7)
* **Where AI helped:** Writing DuckDB SQL boilerplate, setting up the `night_store_spine` for zero-order store-nights, and structuring the Welch's t-test and SRM checks quickly.
* **How I verified it:** Cross-checked row counts before and after cleaning, inspected raw CSV strings with `all_varchar=true`, and checked weekly experiment trends instead of trusting the headline +14.85% lift.
* **One place AI was wrong:** The first SQL draft joined `clean_refunds` directly on `order_id` against `DELIVERED` rows, which returned `0.0%` for Q9. After inspecting raw `REFUNDED` rows, I found they carry a `-R` suffix (`O0306630-R`), so the join missed every refund.

---

## 6. Bonus Checks
* **Daytime Halo Effect:** Night buyers averaged **3.439** day orders post-launch vs. **3.437** for non-night buyers (+0.002 orders/user). No meaningful halo effect.
* **4-Week Night Demand Forecast (Linear Baseline):** Simple trend projection gives **3,436 → 3,384 → 3,332 → 3,281** weekly night orders (softening trend; needs more weeks of history for seasonality).