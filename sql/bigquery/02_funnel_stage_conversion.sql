-- 02_funnel_stage_conversion.sql
-- BigQuery Standard SQL: Sales stage volume, conversion progression, and average dwell days
WITH stage_order AS (
  SELECT 'Prospecting' AS stage_name, 1 AS stage_rank UNION ALL
  SELECT 'Qualified', 2 UNION ALL
  SELECT 'Proposal', 3 UNION ALL
  SELECT 'Negotiation', 4 UNION ALL
  SELECT 'Closed Won', 5
),
stage_metrics AS (
  SELECT
    h.stage_name,
    COUNT(DISTINCT h.opp_id) AS opps_reached,
    SUM(o.amount_usd) AS total_amount_usd,
    AVG(
      CASE
        WHEN h.exited_at IS NOT NULL AND CAST(h.exited_at AS STRING) != ''
        THEN DATE_DIFF(CAST(h.exited_at AS DATE), CAST(h.entered_at AS DATE), DAY)
        ELSE DATE_DIFF(DATE '2026-11-28', CAST(h.entered_at AS DATE), DAY)
      END
    ) AS avg_dwell_days
  FROM opportunity_stage_history h
  JOIN sales_opportunities o ON h.opp_id = o.opp_id
  WHERE h.stage_name != 'Closed Lost'
  GROUP BY h.stage_name
),
with_prev AS (
  SELECT
    so.stage_rank,
    so.stage_name,
    COALESCE(sm.opps_reached, 0) AS opps_reached,
    ROUND(COALESCE(sm.total_amount_usd, 0), 2) AS total_amount_usd,
    ROUND(COALESCE(sm.avg_dwell_days, 0), 1) AS avg_dwell_days,
    LAG(COALESCE(sm.opps_reached, 0)) OVER (ORDER BY so.stage_rank) AS prev_stage_opps,
    FIRST_VALUE(COALESCE(sm.opps_reached, 0)) OVER (ORDER BY so.stage_rank) AS top_funnel_opps
  FROM stage_order so
  LEFT JOIN stage_metrics sm ON so.stage_name = sm.stage_name
)
SELECT
  stage_rank,
  stage_name,
  opps_reached,
  total_amount_usd,
  avg_dwell_days,
  ROUND(COALESCE(SAFE_DIVIDE(opps_reached, prev_stage_opps), 1.0), 4) AS step_conversion_rate,
  ROUND(SAFE_DIVIDE(opps_reached, top_funnel_opps), 4) AS cumulative_conversion_rate
FROM with_prev
ORDER BY stage_rank;
