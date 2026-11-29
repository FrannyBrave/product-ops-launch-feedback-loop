-- 01_qualified_pipeline_coverage.sql
-- BigQuery Standard SQL: Quarterly realized revenue, qualified open pipeline, and coverage ratio by vertical
WITH realized_revenue AS (
  SELECT
    a.vertical,
    SUM(d.spend_usd) AS realized_revenue_usd,
    SUM(d.attributed_booking_value_usd) AS attributed_booking_value_usd
  FROM campaign_delivery_daily d
  JOIN campaigns c ON d.campaign_id = c.campaign_id
  JOIN advertiser_accounts a ON c.account_id = a.account_id
  GROUP BY a.vertical
),
qualified_pipeline AS (
  SELECT
    a.vertical,
    COUNT(DISTINCT o.opp_id) AS open_qualified_opps,
    SUM(o.amount_usd) AS qualified_pipeline_usd,
    SUM(o.amount_usd * o.probability) AS weighted_pipeline_usd
  FROM sales_opportunities o
  JOIN advertiser_accounts a ON o.account_id = a.account_id
  WHERE o.stage IN ('Qualified', 'Proposal', 'Negotiation')
  GROUP BY a.vertical
),
annual_targets AS (
  SELECT
    vertical,
    SUM(target_revenue_usd) AS annual_target_revenue_usd,
    SUM(CASE WHEN quarter = '2026-Q4' THEN target_revenue_usd ELSE 0 END) AS q4_target_revenue_usd
  FROM revenue_targets
  GROUP BY vertical
)
SELECT
  t.vertical,
  ROUND(COALESCE(r.realized_revenue_usd, 0), 2) AS realized_revenue_usd,
  ROUND(t.annual_target_revenue_usd, 2) AS annual_target_revenue_usd,
  ROUND(SAFE_DIVIDE(COALESCE(r.realized_revenue_usd, 0), t.annual_target_revenue_usd), 4) AS attainment_rate,
  COALESCE(p.open_qualified_opps, 0) AS open_qualified_opps,
  ROUND(COALESCE(p.qualified_pipeline_usd, 0), 2) AS qualified_pipeline_usd,
  ROUND(COALESCE(p.weighted_pipeline_usd, 0), 2) AS weighted_pipeline_usd,
  ROUND(SAFE_DIVIDE(COALESCE(p.qualified_pipeline_usd, 0), t.q4_target_revenue_usd), 2) AS q4_pipeline_coverage_x,
  ROUND(SAFE_DIVIDE(COALESCE(r.attributed_booking_value_usd, 0), NULLIF(r.realized_revenue_usd, 0)), 2) AS blended_roas
FROM annual_targets t
LEFT JOIN realized_revenue r ON t.vertical = r.vertical
LEFT JOIN qualified_pipeline p ON t.vertical = p.vertical
ORDER BY realized_revenue_usd DESC;
