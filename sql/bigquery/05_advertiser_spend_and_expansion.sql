-- 05_advertiser_spend_and_expansion.sql
-- BigQuery Standard SQL: Advertiser realized spend, budget pacing, closed-loop ROAS, and expansion candidates
WITH delivery_by_campaign AS (
  SELECT
    campaign_id,
    SUM(spend_usd) AS spend_usd,
    SUM(impressions) AS impressions,
    SUM(clicks) AS clicks,
    SUM(conversions) AS conversions,
    SUM(attributed_booking_value_usd) AS attributed_booking_value_usd
  FROM campaign_delivery_daily
  GROUP BY campaign_id
),
campaign_spend AS (
  SELECT
    c.account_id,
    COUNT(DISTINCT c.campaign_id) AS campaign_count,
    SUM(c.booked_budget_usd) AS total_booked_budget_usd,
    SUM(dc.spend_usd) AS total_spend_usd,
    SUM(dc.impressions) AS total_impressions,
    SUM(dc.clicks) AS total_clicks,
    SUM(dc.conversions) AS total_conversions,
    SUM(dc.attributed_booking_value_usd) AS total_booking_value_usd
  FROM campaigns c
  JOIN delivery_by_campaign dc ON c.campaign_id = dc.campaign_id
  GROUP BY c.account_id
)
SELECT
  a.account_id,
  a.account_name,
  a.vertical,
  a.icp_tier,
  a.owner_rep,
  cs.campaign_count,
  ROUND(cs.total_booked_budget_usd, 2) AS total_booked_budget_usd,
  ROUND(cs.total_spend_usd, 2) AS total_spend_usd,
  ROUND(SAFE_DIVIDE(cs.total_spend_usd, cs.total_booked_budget_usd), 4) AS budget_realization_rate,
  ROUND(SAFE_DIVIDE(cs.total_booking_value_usd, cs.total_spend_usd), 2) AS closed_loop_roas,
  ROUND(GREATEST(0.0, a.annual_media_potential_usd - cs.total_spend_usd), 2) AS estimated_headroom_usd,
  CASE
    WHEN SAFE_DIVIDE(cs.total_booking_value_usd, cs.total_spend_usd) >= 3.5
      AND SAFE_DIVIDE(cs.total_spend_usd, cs.total_booked_budget_usd) >= 0.85
    THEN TRUE
    ELSE FALSE
  END AS expansion_ready
FROM advertiser_accounts a
JOIN campaign_spend cs ON a.account_id = cs.account_id
ORDER BY expansion_ready DESC, closed_loop_roas DESC, total_spend_usd DESC;
