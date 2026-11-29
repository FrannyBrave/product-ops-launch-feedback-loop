-- 04_signed_to_live_bottlenecks.sql
-- BigQuery Standard SQL: Signed-to-live activation velocity and launch blocker share by vertical
WITH campaign_timing AS (
  SELECT
    c.campaign_id,
    a.vertical,
    c.status,
    c.booked_budget_usd,
    CASE
      WHEN c.actual_launch_date IS NOT NULL AND CAST(c.actual_launch_date AS STRING) != ''
      THEN DATE_DIFF(CAST(c.actual_launch_date AS DATE), CAST(c.signed_date AS DATE), DAY)
      ELSE DATE_DIFF(DATE '2026-11-28', CAST(c.signed_date AS DATE), DAY)
    END AS signed_to_live_days,
    CASE
      WHEN c.actual_launch_date IS NOT NULL AND CAST(c.actual_launch_date AS STRING) != ''
        AND CAST(c.actual_launch_date AS DATE) <= CAST(c.target_launch_date AS DATE)
      THEN 1 ELSE 0
    END AS launched_on_time,
    CASE
      WHEN c.actual_launch_date IS NOT NULL AND CAST(c.actual_launch_date AS STRING) != ''
      THEN 1 ELSE 0
    END AS is_launched
  FROM campaigns c
  JOIN advertiser_accounts a ON c.account_id = a.account_id
),
blocker_counts AS (
  SELECT
    a.vertical,
    COUNT(CASE WHEN r.asset_type = 'creative_spec' AND (r.status != 'Approved' OR (r.blocker_reason IS NOT NULL AND r.blocker_reason != '')) THEN 1 END) AS creative_blockers,
    COUNT(CASE WHEN r.asset_type = 'tracking_pixel' AND (r.status != 'Approved' OR (r.blocker_reason IS NOT NULL AND r.blocker_reason != '')) THEN 1 END) AS pixel_blockers
  FROM creative_asset_requirements r
  JOIN campaigns c ON r.campaign_id = c.campaign_id
  JOIN advertiser_accounts a ON c.account_id = a.account_id
  GROUP BY a.vertical
)
SELECT
  ct.vertical,
  COUNT(*) AS total_campaigns,
  SUM(ct.is_launched) AS launched_campaigns,
  COUNT(*) - SUM(ct.is_launched) AS prelaunch_campaigns,
  ROUND(AVG(CASE WHEN ct.is_launched = 1 THEN ct.signed_to_live_days END), 1) AS avg_signed_to_live_days,
  ROUND(SAFE_DIVIDE(SUM(ct.launched_on_time), NULLIF(SUM(ct.is_launched), 0)), 4) AS on_time_launch_rate,
  COALESCE(bc.creative_blockers, 0) AS creative_spec_issues,
  COALESCE(bc.pixel_blockers, 0) AS tracking_pixel_issues,
  ROUND(SUM(CASE WHEN ct.is_launched = 0 THEN ct.booked_budget_usd ELSE 0 END), 2) AS prelaunch_budget_at_risk_usd
FROM campaign_timing ct
LEFT JOIN blocker_counts bc ON ct.vertical = bc.vertical
GROUP BY ct.vertical, bc.creative_blockers, bc.pixel_blockers
ORDER BY avg_signed_to_live_days DESC;
