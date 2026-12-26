# Zippto Night Owl — Complete Answers (Questions 1–12)

All metrics are computed on the cleaned dataset produced by `src/data_cleaning.py` and audited across notebooks `02`–`06`.
PostgreSQL-compatible SQL queries for every question live in `sql/02_all_questions.sql`.

**Shared definitions (`questions.md`):**
- **Night:** orders placed `00:00:00`–`03:59:59` IST (`hour_ist < 4`). Everything else is **day**.
- **Since launch:** orders placed on or after **`2026-09-28 00:00:00` IST** (weeks 9–16; 56 nights through `2026-11-22`).
- **Cleaned data:** `DELIVERED` orders only; duplicates, QA/test orders, and city spellings fixed; timestamps in IST; refund rows (`<order_id>-R`) linked 1-to-1 to their parent delivered order.
- **Costs (`cost_sheet.json`, `cost_rider_by_hour.csv`):** `Net revenue = 22% × (GMV − discount) + delivery fee`; packaging `₹7/order`; night store cost `₹2,300/store-night` across `16` night-enabled stores × `56` nights = `896` store-nights (`0` zero-order store-nights; total `₹2,060,800`).

---

## Master Answer Table

| # | Question | Answer | Source |
|---|----------|--------|--------|
| **1** | How many **delivered orders** are there after cleaning (all 16 weeks)? | **`316,981`** (`2026-08-03 06:00:31` to `2026-11-22 23:59:33` IST) | `sql/02_all_questions.sql` · `notebooks/03_q1_q2_analysis.ipynb` |
| **2** | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | **1. Bengaluru:** ₹32,123,771.74 (33.77%)<br>**2. Mumbai:** ₹29,164,027.49 (30.66%)<br>**3. Gurugram:** ₹17,017,372.66 (17.89%)<br>**4. Hyderabad:** ₹16,815,852.52 (17.68%)<br>**Total:** **₹95,121,024.41** | `sql/02_all_questions.sql` · `notebooks/03_q1_q2_analysis.ipynb` |
| **3** | What **share of orders** since launch are night orders (%)? | **`16.89%`** (`29,343` night of `173,726` total; day = `144,383` / `83.11%`) | `sql/02_all_questions.sql` · `notebooks/04_q3_to_q5_orders_and_sla.ipynb` |
| **4** | What is the **average order value** (GMV) of night and day orders since launch? | **Night:** **₹475.08** (median ₹429.37)<br>**Day:** **₹575.30** (median ₹519.79) | `sql/02_all_questions.sql` · `notebooks/04_q3_to_q5_orders_and_sla.ipynb` |
| **5** | What is the **on-time %** (delivered within promised minutes) for night and day since launch? | **Night:** **`80.31%`** (`23,566 / 29,343`)<br>**Day:** **`66.58%`** (`96,136 / 144,383`) | `sql/02_all_questions.sql` · `notebooks/04_q3_to_q5_orders_and_sla.ipynb` |
| **6** | What is the **contribution margin per order** for night and day since launch? | **Night:** **`-₹21.52`** (`₹113.71` rev − `₹58.00` rider − `₹7.00` pkg − `₹70.23` store cost)<br>**Day:** **`+₹97.17`** (`₹138.99` rev − `₹34.81` rider − `₹7.00` pkg) | `sql/02_all_questions.sql` · `notebooks/05_q6_to_q7_unit_economics.ipynb` |
| **7** | Which **city** has the most negative contribution margin per night order? | **Hyderabad** at **`-₹52.14` / night order** (total `-₹263,896.17`)<br>Ranking: Hyderabad (`-₹52.14`) < Gurugram (`-₹50.65`) < Mumbai (`-₹9.41`) < Bengaluru (`-₹1.77`) | `sql/02_all_questions.sql` · `notebooks/05_q6_to_q7_unit_economics.ipynb` |
| **8** | What is the **night repeat rate** (≥2 night orders among customers with ≥1 since launch)? | **`85.72%`** (`7,687 / 8,968` night customers) | `sql/02_all_questions.sql` · `notebooks/06_q8_to_q12_retention_quality_experiment.ipynb` |
| **9** | What is the **refund rate** (refunded GMV as % of GMV) for night and day since launch? | **Night:** **`2.72%`** (`₹378,998.28 / ₹13,940,154.26`)<br>**Day:** **`1.81%`** (`₹1,503,782.75 / ₹83,063,651.18`) | `sql/02_all_questions.sql` · `notebooks/06_q8_to_q12_retention_quality_experiment.ipynb` |
| **10** | How many **duplicate order rows** did you remove? | **`3,702`** (`1,133` exact raw + `1,022` city-spelling-only + `1,547` cross-system `app` IST vs `legacy_pos` UTC) | `sql/02_all_questions.sql` · `notebooks/02_data_cleaning.ipynb` |
| **11** | How many **raw rows** have timestamps stamped in UTC? | **`102,224`** (`source_system == 'legacy_pos'`, all ending in `Z`) | `sql/02_all_questions.sql` · `notebooks/06_q8_to_q12_retention_quality_experiment.ipynb` |
| **12** | Experiment: **night orders per assigned user** (`free_delivery` vs `control`) and **% lift**? | **Free delivery:** **`0.7467`** (`15,754 / 21,098`)<br>**Control:** **`0.6501`** (`13,589 / 20,902`)<br>**Lift:** **`+14.85%`** (`+0.0966`, 95% CI `[0.0670, 0.1262]`, Welch `t = 6.39`, `p = 1.64 × 10⁻¹⁰`) | `sql/02_all_questions.sql` · `notebooks/06_q8_to_q12_retention_quality_experiment.ipynb` |

---

## Sensitivity & Audit Notes

- **Refunds in Q6/Q7:** Following `cost_sheet.json` literally (`Net revenue = 22% × (GMV − discount) + delivery fee`), Night CM/order = `-₹21.52`, Day = `+₹97.17`. If 22% margin is also deducted on refunded GMV, Night = `-₹24.36`, Day = `+₹94.88`, and city ranking in Q7 is unchanged (Hyderabad `-₹54.67` < Gurugram `-₹53.49` < Mumbai `-₹12.34` < Bengaluru `-₹4.69`).
- **Store-nights in Q6/Q7:** All `16 × 56 = 896` night-enabled store-nights had ≥ 1 order (`0` empty store-nights). Total night store cost = `₹2,060,800`.
- **On-time definition in Q5:** `delivered_minutes <= promised_minutes` (strict `<` gives Night `71.66%`, Day `55.63%`).
- **Launch boundary in Q2/Q9:** 33 pre-launch orders placed on `2026-09-27` (18:00–23:59 IST) have refund rows timestamped on `2026-09-28` totaling `-₹13,216.16`. Linking by parent `order_id` properly excludes them.
- **Experiment integrity in Q12:** All `42,000` customers assigned `2026-09-28`, city mix balanced within `0.5 pp`, zero unassigned night orders, `100%` treatment compliance (`delivery_fee = ₹0` for all `15,754` `free_delivery` orders; `₹25` for all `13,589` `control` orders).

---

## Executive Takeaway & Business Recommendations

1. **Free delivery boosts volume (+14.85%) but destroys unit economics:** The lift comes almost entirely from higher order frequency among already-active night shoppers (`3.47` vs `3.07` orders/user; repeat rate `88.1%` vs `83.3%`), not new-user activation (`21.5%` vs `21.2%`). Waiving the `₹25` fee drops variable CM from **`₹61.99`** (`control`) to **`₹37.26`** (`free_delivery`) per order — a **-31.0% drop in variable CM per assigned user** (`₹40.30` → `₹27.82`).
2. **Keep paid delivery (`₹25`) and scale night ops selectively:** At `₹2,300` fixed store-night cost, break-even is **`37.1` orders/store-night under control** vs **`61.7` under free delivery**.
   - **Bengaluru** (`45.0`/store-night) and **Mumbai** (`40.1`/store-night) are already above break-even with paid delivery.
   - **Gurugram** (`23.4`/store-night) and **Hyderabad** (`22.6`/store-night) are far below break-even — consolidate night coverage to 2 high-demand hub stores per city instead of 4.
3. **Investigate higher night refund rate:** Night orders refund at **`2.72%`** of GMV vs **`1.81%`** for day orders (`4.62%` vs `2.99%` of orders), despite better on-time delivery (`80.3%` vs `66.6%`) — suggesting order-accuracy, stockout, or item-quality issues rather than speed.
