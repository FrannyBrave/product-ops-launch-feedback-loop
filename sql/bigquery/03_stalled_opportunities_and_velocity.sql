-- 03_stalled_opportunities_and_velocity.sql
-- BigQuery Standard SQL: Open opportunities with dwell time and >14 day stalled risk flag
WITH current_stage_entry AS (
  SELECT
    h.opp_id,
    h.stage_name,
    MAX(CAST(h.entered_at AS DATE)) AS entered_stage_date
  FROM opportunity_stage_history h
  WHERE h.exited_at IS NULL OR CAST(h.exited_at AS STRING) = ''
  GROUP BY h.opp_id, h.stage_name
)
SELECT
  o.opp_id,
  o.opp_name,
  a.account_id,
  a.account_name,
  a.vertical,
  a.icp_tier,
  o.opp_type,
  o.stage,
  ROUND(o.amount_usd, 2) AS amount_usd,
  ROUND(o.amount_usd * o.probability, 2) AS weighted_amount_usd,
  o.owner_rep,
  o.close_date,
  DATE_DIFF(DATE '2026-11-28', c.entered_stage_date, DAY) AS days_in_current_stage,
  CASE
    WHEN DATE_DIFF(DATE '2026-11-28', c.entered_stage_date, DAY) > 14 THEN TRUE
    ELSE FALSE
  END AS is_stalled
FROM sales_opportunities o
JOIN advertiser_accounts a ON o.account_id = a.account_id
JOIN current_stage_entry c ON o.opp_id = c.opp_id AND o.stage = c.stage_name
WHERE o.stage NOT IN ('Closed Won', 'Closed Lost')
ORDER BY is_stalled DESC, days_in_current_stage DESC, amount_usd DESC;
