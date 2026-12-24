# Zippto Night Owl — Business Question Answers (Batch 1: Q1 & Q2)

Cleaned using `src/data_cleaning.py` and verified in `notebooks/02_data_cleaning.ipynb` and `notebooks/03_q1_q2_analysis.ipynb`.
SQL equivalents are stored in `sql/01_q1_q2.sql`.

## Answer Table

| # | Question | Answer | Source Query / Notebook |
|---|----------|--------|-------------------------|
| 1 | How many **delivered orders** are there after cleaning (all 16 weeks)? | **316,981** delivered orders (`2026-08-03 06:00:31` to `2026-11-22 23:59:33` IST) | `sql/01_q1_q2.sql` (Q1) · `notebooks/03_q1_q2_analysis.ipynb` |
| 2 | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | **1. Bengaluru:** ₹32,123,771.74 (33.77%)<br>**2. Mumbai:** ₹29,164,027.49 (30.66%)<br>**3. Gurugram:** ₹17,017,372.66 (17.89%)<br>**4. Hyderabad:** ₹16,815,852.52 (17.68%)<br>**Total:** ₹95,121,024.41 across 173,726 delivered orders | `sql/01_q1_q2.sql` (Q2) · `notebooks/03_q1_q2_analysis.ipynb` |

## Detailed Q2 Breakdown (Since Launch: ≥ `2026-09-28 00:00:00` IST)

| Rank | City | Delivered Orders | Gross GMV (₹) | Refund Count | Refund GMV (₹) | Net GMV (₹) | Share (%) |
|-----:|------|-----------------:|--------------:|-------------:|---------------:|------------:|----------:|
| 1 | Bengaluru | 58,749 | 32,768,928.70 | 1,918 | -645,156.96 | 32,123,771.74 | 33.77% |
| 2 | Mumbai | 53,326 | 29,750,190.00 | 1,780 | -586,162.51 | 29,164,027.49 | 30.66% |
| 3 | Gurugram | 31,009 | 17,351,666.92 | 1,003 | -334,294.26 | 17,017,372.66 | 17.89% |
| 4 | Hyderabad | 30,642 | 17,133,019.82 | 976 | -317,167.30 | 16,815,852.52 | 17.68% |
| **Total** | **All Cities** | **173,726** | **97,003,805.44** | **5,677** | **-1,882,781.03** | **95,121,024.41** | **100.00%** |

## Key Data Quality Notes
- **Deduplication:** Removed **3,702** duplicate `order_id` rows (1,133 exact raw duplicates, 1,022 city-spelling-only duplicates, and 1,547 cross-system `app` IST vs `legacy_pos` UTC duplicates).
- **Test orders:** Removed **900** unique QA/test order rows after deduplication (917 in raw CSV).
- **Refund linkage:** All **10,005** refund rows (`<order_id>-R`, stamped exactly 6 hours after the parent order) match a unique delivered order 1-to-1.
- **Launch boundary:** 33 pre-launch orders placed on `2026-09-27` (18:00–23:59 IST) have refund rows timestamped on `2026-09-28` totaling `-₹13,216.16`. Linking by parent `order_id` properly excludes them from post-launch net GMV.
