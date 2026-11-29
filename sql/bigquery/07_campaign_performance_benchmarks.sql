-- 07_campaign_performance_benchmarks.sql
-- BigQuery Standard SQL: Historical campaign benchmarks by audience segment (powering Media Planner)
WITH latest_demand AS (
  SELECT
    segment_id,
    SUM(monthly_searches) AS trailing_3m_searches,
    ROUND(AVG(yoy_search_growth), 4) AS avg_yoy_search_growth
  FROM search_booking_demand
  WHERE CAST(month_start AS DATE) >= DATE '2026-09-01'
  GROUP BY segment_id
),
delivery_perf AS (
  SELECT
    segment_id,
    COUNT(DISTINCT campaign_id) AS historical_campaigns,
    SUM(impressions) AS total_impressions,
    SUM(clicks) AS total_clicks,
    SUM(conversions) AS total_conversions,
    SUM(spend_usd) AS total_spend_usd,
    SUM(attributed_booking_value_usd) AS total_booking_value_usd
  FROM campaign_delivery_daily
  GROUP BY segment_id
)
SELECT
  s.segment_id,
  s.segment_name,
  s.travel_vertical,
  s.origin_region,
  s.intent_window,
  COALESCE(dp.historical_campaigns, 0) AS historical_campaigns,
  ROUND(COALESCE(SAFE_DIVIDE(dp.total_spend_usd, dp.total_impressions) * 1000.0, s.benchmark_cpm), 2) AS realized_ecpm,
  ROUND(COALESCE(SAFE_DIVIDE(dp.total_clicks, dp.total_impressions), s.benchmark_ctr), 4) AS realized_ctr,
  ROUND(COALESCE(SAFE_DIVIDE(dp.total_conversions, dp.total_clicks), s.benchmark_cvr), 4) AS realized_cvr,
  ROUND(COALESCE(SAFE_DIVIDE(dp.total_booking_value_usd, dp.total_spend_usd), 3.2), 2) AS realized_roas,
  s.avg_booking_value_usd,
  COALESCE(ld.trailing_3m_searches, 0) AS trailing_3m_searches,
  COALESCE(ld.avg_yoy_search_growth, 0) AS avg_yoy_search_growth
FROM audience_segments s
LEFT JOIN delivery_perf dp ON s.segment_id = dp.segment_id
LEFT JOIN latest_demand ld ON s.segment_id = ld.segment_id
ORDER BY realized_roas DESC, trailing_3m_searches DESC;
