-- Analytical SQL queries for M5 Store CA_1 Top-100 Exploratory Analysis

-- name: overall_summary
SELECT
    COUNT(DISTINCT ds.item_id) AS item_count,
    COUNT(DISTINCT ds.d) AS day_count,
    MIN(ds.date) AS min_date,
    MAX(ds.date) AS max_date,
    SUM(ds.sales) AS total_units_sold,
    ROUND(AVG(ds.sales), 3) AS mean_daily_units_per_item,
    ROUND(100.0 * SUM(CASE WHEN ds.sales = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS zero_sales_day_pct
FROM daily_sales ds;

-- name: monthly_trend
SELECT
    strftime('%Y-%m', ds.date) AS year_month,
    COUNT(DISTINCT ds.date) AS days_in_month,
    SUM(ds.sales) AS total_units_sold,
    ROUND(AVG(ds.sales), 3) AS mean_daily_units_per_item,
    ROUND(AVG(ds.sell_price), 2) AS avg_sell_price
FROM daily_sales ds
GROUP BY strftime('%Y-%m', ds.date)
ORDER BY year_month;

-- name: weekday_effect
SELECT
    c.wday,
    c.weekday,
    COUNT(*) AS item_days,
    SUM(ds.sales) AS total_units_sold,
    ROUND(AVG(ds.sales), 3) AS mean_daily_units_per_item
FROM daily_sales ds
JOIN calendar c ON ds.d = c.d
GROUP BY c.wday, c.weekday
ORDER BY c.wday;

-- name: event_snap_effect
SELECT
    CASE
        WHEN c.event_type_1 IS NOT NULL AND c.event_type_1 != 'NA' AND c.snap_ca = 1 THEN 'Event + SNAP Day'
        WHEN c.event_type_1 IS NOT NULL AND c.event_type_1 != 'NA' THEN 'Event Day Only (' || c.event_type_1 || ')'
        WHEN c.snap_ca = 1 THEN 'SNAP Day Only'
        ELSE 'Regular Day'
    END AS day_category,
    COUNT(*) AS item_days,
    ROUND(AVG(ds.sales), 3) AS mean_daily_units_per_item,
    ROUND(100.0 * SUM(CASE WHEN ds.sales = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS zero_sales_pct
FROM daily_sales ds
JOIN calendar c ON ds.d = c.d
GROUP BY day_category
ORDER BY mean_daily_units_per_item DESC;

-- name: department_summary
SELECT
    i.dept_id,
    i.cat_id,
    COUNT(DISTINCT i.item_id) AS item_count,
    SUM(ds.sales) AS total_units_sold,
    ROUND(AVG(ds.sales), 3) AS mean_daily_units_per_item,
    ROUND(AVG(ds.sell_price), 2) AS avg_sell_price,
    ROUND(100.0 * SUM(CASE WHEN ds.sales = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS zero_sales_pct
FROM daily_sales ds
JOIN items i ON ds.item_id = i.item_id
GROUP BY i.dept_id, i.cat_id
ORDER BY total_units_sold DESC;

-- name: price_elasticity_summary
WITH item_avg_price AS (
    SELECT item_id, AVG(sell_price) AS mean_price
    FROM daily_sales
    WHERE sell_price IS NOT NULL
    GROUP BY item_id
),
price_buckets AS (
    SELECT
        ds.item_id,
        ds.sales,
        CASE
            WHEN ds.sell_price <= 0.95 * p.mean_price THEN 'Discounted (<= -5%)'
            WHEN ds.sell_price >= 1.05 * p.mean_price THEN 'Premium (>= +5%)'
            ELSE 'Regular (+/-5%)'
        END AS price_regime
    FROM daily_sales ds
    JOIN item_avg_price p ON ds.item_id = p.item_id
    WHERE ds.sell_price IS NOT NULL
)
SELECT
    price_regime,
    COUNT(*) AS item_days,
    ROUND(AVG(sales), 3) AS mean_daily_units_per_item,
    ROUND(100.0 * SUM(CASE WHEN sales = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS zero_sales_pct
FROM price_buckets
GROUP BY price_regime
ORDER BY mean_daily_units_per_item DESC;
