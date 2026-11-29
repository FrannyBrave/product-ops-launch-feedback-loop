-- 09_revenue_forecast_scenarios.sql
-- BigQuery Standard SQL: Monthly realized spend, target revenue, and open-pipeline weighted forecast
WITH monthly_realized AS (
  SELECT
    SUBSTR(CAST(d.report_date AS STRING), 1, 7) AS month_ym,
    SUM(d.spend_usd) AS realized_spend_usd,
    SUM(d.attributed_booking_value_usd) AS attributed_booking_value_usd
  FROM campaign_delivery_daily d
  GROUP BY SUBSTR(CAST(d.report_date AS STRING), 1, 7)
),
monthly_targets AS (
  SELECT
    SUBSTR(CAST(month_start AS STRING), 1, 7) AS month_ym,
    quarter,
    SUM(target_revenue_usd) AS target_revenue_usd
  FROM revenue_targets
  GROUP BY SUBSTR(CAST(month_start AS STRING), 1, 7), quarter
),
monthly_open_pipeline AS (
  SELECT
    SUBSTR(CAST(close_date AS STRING), 1, 7) AS month_ym,
    SUM(amount_usd * probability) AS weighted_pipeline_usd
  FROM sales_opportunities
  WHERE stage NOT IN ('Closed Won', 'Closed Lost')
  GROUP BY SUBSTR(CAST(close_date AS STRING), 1, 7)
)
SELECT
  mt.month_ym,
  mt.quarter,
  ROUND(mt.target_revenue_usd, 2) AS target_revenue_usd,
  ROUND(COALESCE(mr.realized_spend_usd, 0), 2) AS realized_spend_usd,
  ROUND(COALESCE(mp.weighted_pipeline_usd, 0), 2) AS weighted_open_pipeline_usd,
  ROUND(COALESCE(mr.realized_spend_usd, 0) + COALESCE(mp.weighted_pipeline_usd, 0), 2) AS projected_total_usd,
  ROUND(
    SAFE_DIVIDE(
      COALESCE(mr.realized_spend_usd, 0) + COALESCE(mp.weighted_pipeline_usd, 0),
      mt.target_revenue_usd
    ),
    4
  ) AS projected_attainment_rate
FROM monthly_targets mt
LEFT JOIN monthly_realized mr ON mt.month_ym = mr.month_ym
LEFT JOIN monthly_open_pipeline mp ON mt.month_ym = mp.month_ym
ORDER BY mt.month_ym;
