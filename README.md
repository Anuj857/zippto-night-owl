# 🦉 Zippto Night Owl — Unit Economics & Experimentation

[![Live Dashboard](https://img.shields.io/badge/Dashboard-Live_on_Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://zippto1nightowl.streamlit.app)
[![Full Report](https://img.shields.io/badge/Report-Google_Doc-4285F4?logo=googledocs&logoColor=white)](https://docs.google.com/document/d/1I7RWa4bYJFNzXKwxZ943Rsi3TpJtPioAn87extkDQFA/edit?usp=sharing)
[![Engine](https://img.shields.io/badge/Engine-DuckDB-FFF000?logo=duckdb&logoColor=black)](#pipeline-architecture)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](#run-locally)

End-to-end check on **Zippto Night Owl** (00:00–04:00 IST): raw order reconciliation, store-night fixed costs, Q1–Q12 SQL audits, free-delivery experiment diagnostics, and an interactive Streamlit dashboard.

### 🔗 Quick Links
- **Live Interactive Dashboard:** [https://zippto1nightowl.streamlit.app](https://zippto1nightowl.streamlit.app)
- **Executive CFO Memo & Full Report (Google Doc):** [Zippto Night Owl Report](https://docs.google.com/document/d/1I7RWa4bYJFNzXKwxZ943Rsi3TpJtPioAn87extkDQFA/edit?usp=sharing)
- **GitHub Repository:** [https://github.com/Anuj857/zippto-night-owl](https://github.com/Anuj857/zippto-night-owl)

---

## Executive Verdict
**Do not make free night delivery permanent; consolidate low-density night stores first.**
Post-launch night orders generate positive variable contribution margin (**+₹14,29,286.57** across **29,343** orders) and beat daytime on speed (**80.31%** vs **66.58%** on-time). However, once fixed store-night costs (**₹2,300**/store-night, **₹20,60,800.00** total including zero-order nights) are allocated, net night CM drops to **-₹21.52/order**. The free-delivery experiment lifts orders by **+14.85%** overall, but weekly lift fades from **+36.52%** (`2026-09-28`) to **-0.12%** (`2026-11-16`), variable CM/user drops **-30.96%**, and daytime halo is negligible (**+0.002** orders/user).

## Headline Numbers

| Metric | Result | Context |
| :--- | :--- | :--- |
| Order cleaning | `340,249` → `316,981` | `173,726` post-launch (`29,343` Night, `144,383` Day) |
| UTC fix | `102,224` rows | Caught via `all_varchar=true` text check (`Z`/UTC) before IST conversion |
| Deduplication | `3,579` rows | Non-refund `order_id` duplicates removed |
| Refunds (Q9, `-R` strip) | **1.98%** of GMV | `₹19,21,877.97` / `₹9,70,03,805.44` (`5,677` matched orders) |
| Night CM / order | **-₹21.52** | Hyderabad `-₹52.14`, Gurugram `-₹50.65`, Mumbai `-₹9.41`, Bengaluru `-₹1.77` |
| Experiment SRM | `p = 0.3389` | `chi2 = 0.9147` (`20,902` control vs `21,098` free delivery) |
| Novelty decay | `+36.52% → -0.12%` | Week 1 (`2026-09-28`) to Week 8 (`2026-11-16`) |
| Daytime halo | `+0.002` orders/user | `3.439` (night buyers) vs `3.437` (non-night buyers) |

## Repository Structure

```text
zippto-night-owl/
├── app.py                        # Streamlit + Plotly app (filters, city spine, What-If simulator)
├── requirements.txt              # Python dependencies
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