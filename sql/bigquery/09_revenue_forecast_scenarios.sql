-- 09_revenue_forecast_scenarios.sql  (v2 — Stage 6 corrected definition)
-- BigQuery Standard SQL: Monthly delivered media spend vs. target, shown SEPARATELY from probability-weighted
-- open opportunity bookings by expected close month.
--
-- Definitions:
--   delivered_media_spend_usd   Media spend actually delivered in the month (delivered-revenue proxy).
--   weighted_open_bookings_usd  SUM(amount_usd * probability) of open opportunities by expected close month.
--                               This is a BOOKINGS indicator, not recognized revenue: a booked IO delivers (and is
--                               recognized) over its later campaign flight, so the two series are NOT additive.
--   within_target_period        FALSE for months with open pipeline but no revenue target (e.g. 2027 close dates);
--                               these rows are surfaced instead of being silently dropped.
WITH monthly_delivered AS (
  SELECT
    SUBSTR(CAST(d.report_date AS STRING), 1, 7) AS month_ym,
    SUM(d.spend_usd) AS delivered_media_spend_usd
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
monthly_open_bookings AS (
  SELECT
    SUBSTR(CAST(close_date AS STRING), 1, 7) AS month_ym,
    COUNT(*) AS open_opps_closing,
    SUM(amount_usd) AS unweighted_open_bookings_usd,
    SUM(amount_usd * probability) AS weighted_open_bookings_usd
  FROM sales_opportunities
  WHERE stage NOT IN ('Closed Won', 'Closed Lost')
  GROUP BY SUBSTR(CAST(close_date AS STRING), 1, 7)
),
all_months AS (
  SELECT DISTINCT month_ym FROM (
    SELECT month_ym FROM monthly_targets
    UNION ALL
    SELECT month_ym FROM monthly_delivered
    UNION ALL
    SELECT month_ym FROM monthly_open_bookings
  ) u
)
SELECT
  m.month_ym,
  mt.quarter,
  CASE WHEN mt.month_ym IS NULL THEN FALSE ELSE TRUE END AS within_target_period,
  ROUND(mt.target_revenue_usd, 2) AS target_revenue_usd,
  ROUND(COALESCE(md.delivered_media_spend_usd, 0), 2) AS delivered_media_spend_usd,
  ROUND(SAFE_DIVIDE(COALESCE(md.delivered_media_spend_usd, 0), mt.target_revenue_usd), 4) AS delivered_attainment_rate,
  COALESCE(mb.open_opps_closing, 0) AS open_opps_closing,
  ROUND(COALESCE(mb.unweighted_open_bookings_usd, 0), 2) AS unweighted_open_bookings_usd,
  ROUND(COALESCE(mb.weighted_open_bookings_usd, 0), 2) AS weighted_open_bookings_usd
FROM all_months m
LEFT JOIN monthly_targets mt ON m.month_ym = mt.month_ym
LEFT JOIN monthly_delivered md ON m.month_ym = md.month_ym
LEFT JOIN monthly_open_bookings mb ON m.month_ym = mb.month_ym
ORDER BY m.month_ym;
