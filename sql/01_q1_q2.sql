-- Zippto Night Owl Analysis: Questions 1 & 2 (PostgreSQL-compatible SQL)
-- Assumes raw table `orders` loaded from orders.csv

-- ============================================================================
-- Shared CTE: Clean, standardize, convert UTC -> IST, deduplicate, drop tests
-- ============================================================================
WITH normalized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
            ELSE city
        END AS city,
        CASE
            WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
            ELSE created_at::timestamp
        END AS created_at_ist,
        source_system,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test
    FROM orders
),
deduped AS (
    SELECT *
    FROM (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY order_id
                ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
            ) AS rn
        FROM normalized
    ) t
    WHERE rn = 1
      AND is_test = FALSE
)

-- ============================================================================
-- Question 1: How many delivered orders are there after cleaning (all 16 weeks)?
-- ============================================================================
SELECT
    COUNT(*) AS clean_delivered_orders,
    MIN(created_at_ist) AS min_order_ist,
    MAX(created_at_ist) AS max_order_ist
FROM deduped
WHERE status = 'DELIVERED';


-- ============================================================================
-- Question 2: What is the net GMV (GMV minus refunds) by city since launch?
--             Rank the cities.
-- Launch cutoff: 2026-09-28 00:00:00 IST
-- Refunds are separate negative rows (`<order_id>-R`, status = 'REFUNDED')
-- linked back to their parent delivered order by base order_id.
-- ============================================================================
WITH normalized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
            ELSE city
        END AS city,
        CASE
            WHEN source_system = 'legacy_pos'
                THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
            ELSE created_at::timestamp
        END AS created_at_ist,
        source_system,
        status,
        gmv,
        is_test
    FROM orders
),
deduped AS (
    SELECT *
    FROM (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY order_id
                ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END
            ) AS rn
        FROM normalized
    ) t
    WHERE rn = 1
      AND is_test = FALSE
),
delivered_post_launch AS (
    SELECT order_id, city, gmv
    FROM deduped
    WHERE status = 'DELIVERED'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
refunds AS (
    SELECT
        REPLACE(order_id, '-R', '') AS base_order_id,
        gmv AS refund_gmv
    FROM deduped
    WHERE status = 'REFUNDED'
)
SELECT
    RANK() OVER (ORDER BY SUM(d.gmv + COALESCE(r.refund_gmv, 0)) DESC) AS city_rank,
    d.city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv)::numeric, 2) AS gross_gmv_inr,
    COUNT(r.base_order_id) AS refund_count,
    ROUND(SUM(COALESCE(r.refund_gmv, 0))::numeric, 2) AS refund_gmv_inr,
    ROUND(SUM(d.gmv + COALESCE(r.refund_gmv, 0))::numeric, 2) AS net_gmv_inr,
    ROUND(
        100.0 * SUM(d.gmv + COALESCE(r.refund_gmv, 0))
        / SUM(SUM(d.gmv + COALESCE(r.refund_gmv, 0))) OVER (),
        2
    ) AS share_of_net_gmv_pct
FROM delivered_post_launch d
LEFT JOIN refunds r
    ON d.order_id = r.base_order_id
GROUP BY d.city
ORDER BY city_rank;
