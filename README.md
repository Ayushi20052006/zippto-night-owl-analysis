# Zippto Night Owl Analysis

A data analytics project investigating the business impact of **midnight-to-4 AM IST grocery deliveries** and the **free night delivery experiment** offered by Zippto (India AI Open, Round 2 — 16 weeks, `3 Aug – 22 Nov 2026`).

## Submission Deliverables

- **PDF Report:** [`reports/Zippto_Night_Owl_Report.pdf`](reports/Zippto_Night_Owl_Report.pdf) (2-page executive report with all 12 answers, charts, audit, and recommendations)
- **Markdown Answers Table:** [`reports/answers_all_12.md`](reports/answers_all_12.md)
- **SQL Queries (PostgreSQL):** [`sql/all_questions.sql`](sql/all_questions.sql) (covers Q1–Q12 with shared cleaning CTEs)
- **Interactive Dashboard (Streamlit):** [`dashboard/app.py`](dashboard/app.py) — deploy directly on [Streamlit Community Cloud](https://share.streamlit.io) with main file path `dashboard/app.py` (pre-aggregated data bundled under `dashboard/data/`)
- **Notebooks:** [`notebooks/`](notebooks/) (`01` exploration → `02` cleaning audit → `03`–`06` Q1–Q12 analysis, all executed & validated)
- **Cleaning Pipeline:** [`src/data_cleaning.py`](src/data_cleaning.py) & [`src/build_dashboard_data.py`](src/build_dashboard_data.py)

## Key Headline Results (All 12 Questions)

| # | Question | Answer |
|---|----------|--------|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | **1. Bengaluru** ₹32.12M · **2. Mumbai** ₹29.16M · **3. Gurugram** ₹17.02M · **4. Hyderabad** ₹16.82M (**Total:** ₹95.12M) |
| 3 | Night order share since launch | **16.89%** (`29,343 / 173,726`) |
| 4 | Average order value (GMV) | **Night:** ₹475.08 · **Day:** ₹575.30 |
| 5 | On-time % (`delivered_minutes <= promised_minutes`) | **Night:** **80.31%** · **Day:** **66.58%** |
| 6 | Contribution margin / order since launch | **Night:** **-₹21.52** · **Day:** **+₹97.17** |
| 7 | Most negative CM / night order city | **Hyderabad** (**-₹52.14**) |
| 8 | Night repeat rate (≥ 2 night orders) | **85.72%** (`7,687 / 8,968`) |
| 9 | Refund rate (refunded GMV % of GMV) | **Night:** **2.72%** · **Day:** **1.81%** |
| 10 | Duplicate order rows removed | **3,702** (`1,133` exact + `1,022` spelling + `1,547` cross-system) |
| 11 | Raw rows stamped in UTC | **102,224** (`legacy_pos`, trailing `Z`) |
| 12 | Experiment night orders/user & % lift | **Free delivery:** 0.7467 vs **Control:** 0.6501 (**+14.85% lift**, `p = 1.64×10⁻¹⁰`) |

## Recommendation Summary

1. **Retain the ₹25 night delivery fee** — free delivery increases order volume (`+14.85%`) via repeat frequency, but cuts variable CM/order from `₹61.99` to `₹37.26` (**-31% variable profit/user**).
2. **Consolidate night stores in Gurugram & Hyderabad** — Bengaluru (`45.0`/store-night) and Mumbai (`40.1`) beat paid-delivery break-even (`37.1`), while Gurugram (`23.4`) and Hyderabad (`22.6`) are far below.
3. **Investigate night refunds** (`2.72%` vs `1.81%` day) despite faster SLA (`80.3%` vs `66.6%`).

## Project Structure

```text
├── dashboard/
│   ├── app.py                 # Streamlit interactive dashboard
│   ├── requirements.txt       # Minimal deps for Streamlit Cloud
│   └── data/                  # Pre-aggregated CSV/JSON (~22 KB)
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_q1_q2_analysis.ipynb
│   ├── 04_q3_to_q5_orders_and_sla.ipynb
│   ├── 05_q6_to_q7_unit_economics.ipynb
│   └── 06_q8_to_q12_retention_quality_experiment.ipynb
├── reports/
│   ├── Zippto_Night_Owl_Report.pdf
│   └── answers_all_12.md
├── sql/
│   └── all_questions.sql
└── src/
    ├── data_cleaning.py
    └── build_dashboard_data.py
```

## Run Locally

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 1. Clean raw dataset (requires Zippto v1.1 CSVs under data/raw/)
python src/data_cleaning.py
python src/build_dashboard_data.py

# 2. Launch interactive dashboard
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```
