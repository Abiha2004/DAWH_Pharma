-- ============================================================================
-- BI SEMANTIC LAYER  (Phase 1-BI · Sales & Demand Intelligence)
-- ----------------------------------------------------------------------------
-- The BI dashboard never touches raw / staging tables. It reads only these
-- business-friendly views, which sit on top of the pre-aggregated
-- materialized views in schema "mart" (refreshed CONCURRENTLY by sdi_05 after
-- every refresh) and the conformed dimensions of the gold star schema.
--
--   gold star schema  ->  mart.mv_* (pre-aggregated)  ->  bi.v_* (business names)  ->  Grafana BI
--
-- Every view is month-grained, so the Grafana time picker filters on month
-- and every number is reproducible from the facts.
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS bi;

-- What each refresh added to the warehouse (proves the BI layer is refreshed).
CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_refresh_contribution AS
SELECT b.refresh_id,
       count(*)                     AS sales_txns,
       sum(f.quantity_sold_packs)   AS units,
       sum(f.net_sales_usd)         AS net_sales,
       sum(f.gross_margin_usd)      AS gross_margin,
       min(f.sale_date_key)         AS first_sale_date_key,
       max(f.sale_date_key)         AS last_sale_date_key
FROM dwh.fact_pharmacy_sales f
JOIN ops.batch_load_log b ON b.batch_id = f._batch_id
GROUP BY b.refresh_id;
CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_rc ON mart.mv_refresh_contribution (refresh_id);

-- 1) Sales cube: month x medicine x channel x fulfilling warehouse
CREATE OR REPLACE VIEW bi.v_sales AS
SELECT x.month_start_date                         AS month,
       m.medicine_id, m.brand_name, m.generic_name,
       m.disease_category, m.therapeutic_class,
       CASE WHEN m.cold_chain_flag THEN 'Cold chain' ELSE 'Ambient' END AS storage_type,
       c.channel_name, c.channel_group,
       w.warehouse_name, w.region                 AS warehouse_region,
       x.txn_count, x.units, x.gross_sales, x.discount, x.net_sales, x.cogs, x.gross_margin,
       x.returned_units
FROM mart.mv_sales_month_med_channel x
JOIN dwh.dim_medicine  m ON m.medicine_key  = x.medicine_key
JOIN dwh.dim_channel   c ON c.channel_key   = x.channel_key
JOIN dwh.dim_warehouse w ON w.warehouse_key = x.warehouse_key
WHERE x.medicine_key > 0;

-- 2) Hospital demand: month x hospital x medicine (forecast vs actual, unmet demand)
CREATE OR REPLACE VIEW bi.v_hospital_demand AS
SELECT x.month_start_date                         AS month,
       o.org_name                                 AS hospital, o.org_type AS hospital_type,
       o.hospital_size_band, o.region             AS hospital_region,
       m.medicine_id, m.brand_name, m.disease_category,
       x.forecast, x.requested, x.approved, x.received, x.dispensed, x.consumed,
       x.wastage, x.unfulfilled, x.stockout_days, x.demand_rows, x.sum_service_level,
       abs(x.forecast - x.consumed)               AS abs_forecast_error
FROM mart.mv_demand_month_hospital x
JOIN dwh.dim_organization o ON o.org_key = x.org_key
JOIN dwh.dim_medicine     m ON m.medicine_key = x.medicine_key
WHERE x.medicine_key > 0;

-- 3) Warehouse stock & health: month x warehouse x medicine
CREATE OR REPLACE VIEW bi.v_warehouse_stock AS
SELECT x.month_start_date                         AS month,
       w.warehouse_name, w.region                 AS warehouse_region,
       w.total_capacity_packs,
       m.medicine_id, m.brand_name, m.disease_category,
       CASE WHEN m.cold_chain_flag THEN 'Cold chain' ELSE 'Ambient' END AS storage_type,
       x.snapshot_rows, x.sum_available_qty,
       -- average packs on hand per day in that month
       x.sum_available_qty::numeric
         / extract(day FROM (x.month_start_date + interval '1 month - 1 day'))  AS avg_daily_stock,
       x.stockout_lot_days, x.near_expiry_lot_days, x.fefo_compliant_lot_days,
       x.expired_qty, x.damaged_qty, x.shipped_qty
FROM mart.mv_inventory_month_wh_med x
JOIN dwh.dim_warehouse w ON w.warehouse_key = x.warehouse_key
JOIN dwh.dim_medicine  m ON m.medicine_key  = x.medicine_key
WHERE x.warehouse_key > 0 AND x.medicine_key > 0;

-- 4) Refresh evidence for the BI dashboard
CREATE OR REPLACE VIEW bi.v_refresh_contribution AS
SELECT r.refresh_id,
       CASE WHEN r.refresh_id = 'R0' THEN 'History 2023-2025'
            ELSE to_char(to_date(r.first_sale_date_key::text, 'YYYYMMDD'), 'Mon YYYY') END AS data_period,
       r.sales_txns, r.units, r.net_sales, r.gross_margin,
       l.finished_at
FROM mart.mv_refresh_contribution r
LEFT JOIN ops.refresh_log l ON l.refresh_id = r.refresh_id;

-- grafana_reader already has pg_read_all_data, so the new schema is readable without extra grants.
