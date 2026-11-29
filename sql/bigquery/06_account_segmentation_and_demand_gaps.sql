-- 06_account_segmentation_and_demand_gaps.sql
-- BigQuery Standard SQL: Untapped ICP accounts aligned to high-growth first-party travel search segments
WITH recent_demand AS (
  SELECT
    segment_id,
    SUM(monthly_searches) AS trailing_3m_searches,
    ROUND(AVG(yoy_search_growth), 4) AS avg_yoy_search_growth
  FROM search_booking_demand
  WHERE CAST(month_start AS DATE) >= DATE '2026-09-01'
  GROUP BY segment_id
),
signal_summary AS (
  SELECT
    account_id,
    COUNT(*) AS signal_count,
    MAX(strength_score) AS top_signal_strength,
    MAX(signal_date) AS latest_signal_date
  FROM buying_signals
  GROUP BY account_id
),
active_spend AS (
  SELECT
    c.account_id,
    SUM(d.spend_usd) AS realized_spend_usd
  FROM campaigns c
  JOIN campaign_delivery_daily d ON c.campaign_id = d.campaign_id
  GROUP BY c.account_id
)
SELECT
  a.account_id,
  a.account_name,
  a.vertical,
  a.icp_tier,
  a.account_status,
  a.annual_media_potential_usd,
  s.segment_name,
  COALESCE(rd.trailing_3m_searches, 0) AS trailing_3m_searches,
  COALESCE(rd.avg_yoy_search_growth, 0) AS avg_yoy_search_growth,
  COALESCE(ss.signal_count, 0) AS signal_count,
  COALESCE(ss.top_signal_strength, 0) AS top_signal_strength,
  ROUND(COALESCE(sp.realized_spend_usd, 0), 2) AS realized_spend_usd
FROM advertiser_accounts a
JOIN audience_segments s ON a.primary_segment_id = s.segment_id
LEFT JOIN recent_demand rd ON s.segment_id = rd.segment_id
LEFT JOIN signal_summary ss ON a.account_id = ss.account_id
LEFT JOIN active_spend sp ON a.account_id = sp.account_id
ORDER BY realized_spend_usd ASC, avg_yoy_search_growth DESC, top_signal_strength DESC;
