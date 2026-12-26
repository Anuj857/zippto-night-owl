# Zippto Night Owl

End-to-end check on **Zippto Night Owl** (00:00–04:00 IST): raw order reconciliation, store-night fixed costs, Q1–Q12 SQL audits, experiment diagnostics, and an interactive Streamlit dashboard.

> **Dashboard:** *Pending deploy — paste Streamlit Cloud URL here after first build* · **Report:** Public Google Doc (1-page CFO memo + full write-up)

## Bottom Line
Keep late-night operations selective rather than permanently free. Post-launch night orders generate **+₹14,29,286.57** in variable contribution margin across **29,343** orders and beat daytime on speed (**80.31%** vs **66.58%** on-time), but **₹20,60,800.00** in fixed store-night costs (`₹2,300`/store-night, including zero-order nights) brings net CM to **-₹21.52/order**. The free-delivery experiment shows **+14.85%** overall lift, yet weekly lift fades from **+36.52%** (`2026-09-28`) to **-0.12%** (`2026-11-16`), variable CM/user drops **-30.96%**, and daytime halo is negligible (**+0.002** orders/user).

## Headline Numbers

| Check | Result | Context |
| :--- | :--- | :--- |
| Order cleaning | `340,249` → `316,981` | `173,726` post-launch (`29,343` Night, `144,383` Day) |
| UTC fix | `102,224` rows | Caught via text check (`Z`/UTC) before IST conversion |
| Deduplication | `3,579` rows | Non-refund `order_id` duplicates removed |
| Refunds (Q9, `-R` strip) | **1.98%** of GMV | `₹19,21,877.97` / `₹9,70,03,805.44` (`5,677` matched orders) |
| Night CM / order | **-₹21.52** | Hyderabad `-₹52.14`, Gurugram `-₹50.65`, Mumbai `-₹9.41`, Bengaluru `-₹1.77` |
| Experiment SRM | `p = 0.3389` | `20,902` control vs `21,098` free delivery |
| Daytime halo | `+0.002` orders/user | `3.439` (night buyers) vs `3.437` (non-night buyers) |

## What Lives Where

```text
├── app.py                        # Streamlit + Plotly app (filters, city spine, What-If simulator)
├── requirements.txt              # App dependencies
├── .gitignore                    # Keeps raw data/, *.duckdb, and runtime artifacts out of git
├── report/
│   ├── cfo_memo.md               # 1-page decision memo (Page 1 of the Google Doc)
│   └── report_draft.md           # Full analysis report (M1–M7)
├── sql/
│   └── queries.sql               # Q1–Q12 DuckDB verification queries
├── src/
│   ├── config.py                 # Paths and shared helpers
│   ├── 00_schema_audit.py        # Raw schema & timezone suffix check
│   ├── 01_clean_reconcile.py     # Deduplication, refund split, M1 log
│   ├── 02_unit_economics_q1_q12.py # Cost waterfall & Q1–Q12 outputs
│   ├── 03_experiment_and_bonus.py # SRM, CIs, weekly lift, halo & baseline
│   ├── patch_q9_q11.py           # Initial refund/UTC investigation
│   └── q9_refund_check.py        # Final -R refund reconciliation
└── outputs/
    ├── clean_orders.parquet
    ├── night_store_spine.parquet
    ├── m1_reconciliation.csv
    ├── m4_itt_summary.csv
    └── m4_weekly_lift.csv