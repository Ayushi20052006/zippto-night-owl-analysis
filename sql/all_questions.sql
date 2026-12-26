-- Zippto Night Owl Analysis: All 12 Business Questions (PostgreSQL-compatible SQL)
-- Assumes tables loaded from raw CSV/JSON files:
--   orders (orders.csv)
--   stores (stores.csv)
--   cost_rider_by_hour (cost_rider_by_hour.csv)
--   experiment_assignment (experiment_assignment.csv)
-- Cost sheet constants (cost_sheet.json):
--   gross_margin_on_goods = 0.22
--   packaging_cost_per_order = 7.00
--   night_store_cost_per_store_per_night_inr = 2300.00
-- Launch cutoff: 2026-09-28 00:00:00 IST
-- Night definition: 00:00 <= hour_ist < 04:00 (hours 0, 1, 2, 3)

-- ============================================================================
-- Reusable cleaned orders CTE (paste before Q1–Q9, Q12 as needed)
-- ============================================================================
-- WITH normalized AS (
--     SELECT
--         order_id, customer_id, store_id, rider_id,
--         CASE LOWER(TRIM(city))
--             WHEN 'bengaluru' THEN 'Bengaluru'
--             WHEN 'bangalore' THEN 'Bengaluru'
--             WHEN 'blr'       THEN 'Bengaluru'
--             WHEN 'mumbai'    THEN 'Mumbai'
--             WHEN 'bombay'    THEN 'Mumbai'
--             WHEN 'gurugram'  THEN 'Gurugram'
--             WHEN 'gurgaon'   THEN 'Gurugram'
--             WHEN 'hyderabad' THEN 'Hyderabad'
--             WHEN 'hyd'       THEN 'Hyderabad'
--             ELSE city
--         END AS city,
--         CASE
--             WHEN source_system = 'legacy_pos'
--                 THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
--             ELSE created_at::timestamp
--         END AS created_at_ist,
--         source_system, status, gmv, discount, delivery_fee,
--         promo_code, promised_minutes, delivered_minutes, is_test
--     FROM orders
-- ),
-- deduped AS (
--     SELECT *
--     FROM (
--         SELECT *,
--                ROW_NUMBER() OVER (
--                    PARTITION BY order_id
--                    ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
--                ) AS rn
--         FROM normalized
--     ) t
--     WHERE rn = 1 AND is_test = FALSE
-- ),
-- delivered_post_launch AS (
--     SELECT
--         *,
--         EXTRACT(HOUR FROM created_at_ist)::int AS hour_ist,
--         DATE(created_at_ist) AS date_ist,
--         (EXTRACT(HOUR FROM created_at_ist) < 4) AS is_night
--     FROM deduped
--     WHERE status = 'DELIVERED'
--       AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
-- ),
-- refunds AS (
--     SELECT
--         REPLACE(order_id, '-R', '') AS base_order_id,
--         gmv AS refund_gmv
--     FROM deduped
--     WHERE status = 'REFUNDED'
-- )


-- ============================================================================
-- Q1: Delivered orders after cleaning (all 16 weeks)
-- ============================================================================
WITH normalized AS (
    SELECT order_id, source_system, status, is_test,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
)
SELECT
    COUNT(*) AS clean_delivered_orders,
    MIN(created_at_ist) AS min_order_ist,
    MAX(created_at_ist) AS max_order_ist
FROM deduped
WHERE status = 'DELIVERED';


-- ============================================================================
-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
-- ============================================================================
WITH normalized AS (
    SELECT order_id, source_system, status, gmv, is_test,
           CASE LOWER(TRIM(city))
               WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
               WHEN 'mumbai' THEN 'Mumbai'       WHEN 'bombay' THEN 'Mumbai'
               WHEN 'gurugram' THEN 'Gurugram'   WHEN 'gurgaon' THEN 'Gurugram'
               WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
               ELSE city END AS city,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
delivered_post_launch AS (
    SELECT order_id, city, gmv
    FROM deduped
    WHERE status = 'DELIVERED' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
refunds AS (
    SELECT REPLACE(order_id, '-R', '') AS base_order_id, gmv AS refund_gmv
    FROM deduped WHERE status = 'REFUNDED'
)
SELECT
    RANK() OVER (ORDER BY SUM(d.gmv + COALESCE(r.refund_gmv, 0)) DESC) AS city_rank,
    d.city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv)::numeric, 2) AS gross_gmv_inr,
    ROUND(SUM(COALESCE(r.refund_gmv, 0))::numeric, 2) AS refund_gmv_inr,
    ROUND(SUM(d.gmv + COALESCE(r.refund_gmv, 0))::numeric, 2) AS net_gmv_inr
FROM delivered_post_launch d
LEFT JOIN refunds r ON d.order_id = r.base_order_id
GROUP BY d.city
ORDER BY city_rank;


-- ============================================================================
-- Q3: Share of orders since launch that are night orders (%)
-- Q4: Average order value (GMV) of night vs day orders since launch
-- Q5: On-time % (delivered_minutes <= promised_minutes) night vs day
-- ============================================================================
WITH normalized AS (
    SELECT order_id, source_system, status, gmv, promised_minutes, delivered_minutes, is_test,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
post_launch AS (
    SELECT
        *,
        CASE WHEN EXTRACT(HOUR FROM created_at_ist) < 4 THEN 'night' ELSE 'day' END AS daypart
    FROM deduped
    WHERE status = 'DELIVERED' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
)
SELECT
    daypart,
    COUNT(*) AS delivered_orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS order_share_pct,   -- Q3
    ROUND(AVG(gmv)::numeric, 2) AS avg_order_value_gmv_inr,                  -- Q4
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct  -- Q5
FROM post_launch
GROUP BY daypart
ORDER BY daypart DESC;


-- ============================================================================
-- Q6: Contribution margin per order — night vs day since launch
-- Net revenue = 0.22 * (GMV - discount) + delivery_fee
-- Costs = rider_cost_by_hour + packaging (7.00) + night store cost
--         (2300.00 per night-enabled store per night, incl. 0-order store-nights)
-- ============================================================================
WITH normalized AS (
    SELECT order_id, store_id, source_system, status, gmv, discount, delivery_fee, is_test,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
post_launch AS (
    SELECT
        d.*,
        EXTRACT(HOUR FROM d.created_at_ist)::int AS hour_ist,
        CASE WHEN EXTRACT(HOUR FROM d.created_at_ist) < 4 THEN 'night' ELSE 'day' END AS daypart
    FROM deduped d
    WHERE status = 'DELIVERED' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
store_nights AS (
    SELECT COUNT(*) * 2300.0 AS total_night_store_cost
    FROM stores s
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS dt
    WHERE s.night_enabled = TRUE
),
order_economics AS (
    SELECT
        p.daypart,
        (0.22 * (p.gmv - p.discount) + p.delivery_fee) AS net_revenue,
        rc.rider_cost_per_order,
        7.0 AS packaging_cost
    FROM post_launch p
    JOIN cost_rider_by_hour rc ON p.hour_ist = rc.hour
)
SELECT
    oe.daypart,
    COUNT(*) AS orders,
    ROUND(AVG(oe.net_revenue)::numeric, 2) AS avg_net_revenue,
    ROUND(AVG(oe.rider_cost_per_order)::numeric, 2) AS avg_rider_cost,
    7.00 AS packaging_cost,
    ROUND((CASE WHEN oe.daypart = 'night' THEN MAX(sn.total_night_store_cost) / COUNT(*) ELSE 0 END)::numeric, 2) AS avg_night_store_cost,
    ROUND((
        (SUM(oe.net_revenue - oe.rider_cost_per_order - oe.packaging_cost)
         - CASE WHEN oe.daypart = 'night' THEN MAX(sn.total_night_store_cost) ELSE 0 END)
        / COUNT(*)
    )::numeric, 2) AS contribution_margin_per_order
FROM order_economics oe
CROSS JOIN store_nights sn
GROUP BY oe.daypart
ORDER BY oe.daypart DESC;


-- ============================================================================
-- Q7: City with the most negative contribution margin per night order
-- ============================================================================
WITH normalized AS (
    SELECT order_id, store_id, source_system, status, gmv, discount, delivery_fee, is_test,
           CASE LOWER(TRIM(city))
               WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
               WHEN 'mumbai' THEN 'Mumbai'       WHEN 'bombay' THEN 'Mumbai'
               WHEN 'gurugram' THEN 'Gurugram'   WHEN 'gurgaon' THEN 'Gurugram'
               WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
               ELSE city END AS city,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
night_orders AS (
    SELECT d.*, EXTRACT(HOUR FROM d.created_at_ist)::int AS hour_ist
    FROM deduped d
    WHERE status = 'DELIVERED'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) < 4
),
city_store_nights AS (
    SELECT s.city, COUNT(*) * 2300.0 AS night_store_cost
    FROM stores s
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS dt
    WHERE s.night_enabled = TRUE
    GROUP BY s.city
)
SELECT
    n.city,
    COUNT(*) AS night_orders,
    ROUND(MAX(csn.night_store_cost)::numeric, 2) AS total_store_cost,
    ROUND((MAX(csn.night_store_cost) / COUNT(*))::numeric, 2) AS avg_store_cost_per_order,
    ROUND((
        (SUM(0.22 * (n.gmv - n.discount) + n.delivery_fee - rc.rider_cost_per_order - 7.0)
         - MAX(csn.night_store_cost))
        / COUNT(*)
    )::numeric, 2) AS cm_per_night_order
FROM night_orders n
JOIN cost_rider_by_hour rc ON n.hour_ist = rc.hour
JOIN city_store_nights csn ON n.city = csn.city
GROUP BY n.city
ORDER BY cm_per_night_order ASC;


-- ============================================================================
-- Q8: Night repeat rate (% of night customers with >= 2 night orders since launch)
-- ============================================================================
WITH normalized AS (
    SELECT order_id, customer_id, source_system, status, is_test,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
cust_night_counts AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM deduped
    WHERE status = 'DELIVERED'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) < 4
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END), 2) AS night_repeat_rate_pct
FROM cust_night_counts;


-- ============================================================================
-- Q9: Refund rate (refunded GMV as % of GMV) — night vs day since launch
-- ============================================================================
WITH normalized AS (
    SELECT order_id, source_system, status, gmv, is_test,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
delivered_post_launch AS (
    SELECT
        order_id,
        gmv,
        CASE WHEN EXTRACT(HOUR FROM created_at_ist) < 4 THEN 'night' ELSE 'day' END AS daypart
    FROM deduped
    WHERE status = 'DELIVERED' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
refunds AS (
    SELECT REPLACE(order_id, '-R', '') AS base_order_id, gmv AS refund_gmv
    FROM deduped WHERE status = 'REFUNDED'
)
SELECT
    d.daypart,
    ROUND(SUM(d.gmv)::numeric, 2) AS gross_gmv_inr,
    ROUND(SUM(-COALESCE(r.refund_gmv, 0))::numeric, 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(-COALESCE(r.refund_gmv, 0)) / SUM(d.gmv), 2) AS refund_rate_gmv_pct
FROM delivered_post_launch d
LEFT JOIN refunds r ON d.order_id = r.base_order_id
GROUP BY d.daypart
ORDER BY d.daypart DESC;


-- ============================================================================
-- Q10: Duplicate order rows removed
-- ============================================================================
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM orders;


-- ============================================================================
-- Q11: Raw rows with timestamps stamped in UTC
-- ============================================================================
SELECT
    COUNT(*) AS raw_utc_rows
FROM orders
WHERE source_system = 'legacy_pos';   -- identical to created_at LIKE '%Z'


-- ============================================================================
-- Q12: Free-delivery experiment — night orders per assigned user & % lift
-- ============================================================================
WITH normalized AS (
    SELECT order_id, customer_id, source_system, status, is_test,
           CASE WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
                ELSE created_at::timestamp END AS created_at_ist
    FROM orders
),
deduped AS (
    SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
        ) AS rn
        FROM normalized
    ) t WHERE rn = 1 AND is_test = FALSE
),
night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM deduped
    WHERE status = 'DELIVERED'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) < 4
    GROUP BY customer_id
),
group_stats AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(n.night_orders, 0)) AS total_night_orders,
        AVG(COALESCE(n.night_orders, 0)::numeric) AS night_orders_per_user
    FROM experiment_assignment e
    LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
    GROUP BY e.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (night_orders_per_user - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ())
        / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (),
        2
    ) AS lift_vs_control_pct
FROM group_stats
ORDER BY experiment_group DESC;
