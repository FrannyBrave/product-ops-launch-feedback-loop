-- 01_qualified_pipeline_coverage.sql  (v2 — Stage 6 corrected definition)
-- BigQuery Standard SQL: Delivered media revenue vs. targets, qualified open pipeline, and Q4 2026 pipeline coverage by vertical.
--
-- Definitions (as of 2026-11-28, applicable quarter = 2026-Q4 = 2026-10-01..2026-12-31):
--   realized_revenue_usd            Delivered media spend in campaign_delivery_daily (dataset window Feb–Nov 2026), used as the delivered-revenue proxy.
--   qualified_pipeline_usd          ALL open Qualified/Proposal/Negotiation amounts, any expected close date (bookings value, not revenue).
--   q4_qualified_pipeline_usd       Open qualified amounts with expected close_date inside 2026-Q4 (the only deals eligible for Q4 coverage).
--   post_q4_qualified_pipeline_usd  Open qualified amounts expected to close after 2026-Q4 (excluded from Q4 coverage; surfaced separately).
--   overdue_qualified_pipeline_usd  Open qualified amounts whose expected close_date is before the quarter start (excluded; surfaced separately).
--   q4_coverage_vs_full_target_x    q4_qualified_pipeline_usd / Q4 target.
--   q4_coverage_vs_remaining_gap_x  q4_qualified_pipeline_usd / MAX(Q4 target - Q4 delivered spend, 0); NULL when the gap is already closed.
WITH realized_revenue AS (
  SELECT
    a.vertical,
    SUM(d.spend_usd) AS realized_revenue_usd,
    SUM(CASE WHEN CAST(d.report_date AS DATE) BETWEEN DATE '2026-10-01' AND DATE '2026-12-31' THEN d.spend_usd ELSE 0 END) AS q4_realized_revenue_usd,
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
    SUM(o.amount_usd * o.probability) AS weighted_pipeline_usd,
    COUNT(DISTINCT CASE WHEN CAST(o.close_date AS DATE) BETWEEN DATE '2026-10-01' AND DATE '2026-12-31' THEN o.opp_id END) AS q4_open_qualified_opps,
    SUM(CASE WHEN CAST(o.close_date AS DATE) BETWEEN DATE '2026-10-01' AND DATE '2026-12-31' THEN o.amount_usd ELSE 0 END) AS q4_qualified_pipeline_usd,
    SUM(CASE WHEN CAST(o.close_date AS DATE) > DATE '2026-12-31' THEN o.amount_usd ELSE 0 END) AS post_q4_qualified_pipeline_usd,
    SUM(CASE WHEN CAST(o.close_date AS DATE) < DATE '2026-10-01' THEN o.amount_usd ELSE 0 END) AS overdue_qualified_pipeline_usd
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
  COALESCE(p.q4_open_qualified_opps, 0) AS q4_open_qualified_opps,
  ROUND(COALESCE(p.q4_qualified_pipeline_usd, 0), 2) AS q4_qualified_pipeline_usd,
  ROUND(COALESCE(p.post_q4_qualified_pipeline_usd, 0), 2) AS post_q4_qualified_pipeline_usd,
  ROUND(COALESCE(p.overdue_qualified_pipeline_usd, 0), 2) AS overdue_qualified_pipeline_usd,
  ROUND(t.q4_target_revenue_usd, 2) AS q4_target_revenue_usd,
  ROUND(COALESCE(r.q4_realized_revenue_usd, 0), 2) AS q4_realized_revenue_usd,
  ROUND(GREATEST(t.q4_target_revenue_usd - COALESCE(r.q4_realized_revenue_usd, 0), 0), 2) AS q4_remaining_target_gap_usd,
  ROUND(SAFE_DIVIDE(COALESCE(p.q4_qualified_pipeline_usd, 0), t.q4_target_revenue_usd), 3) AS q4_coverage_vs_full_target_x,
  ROUND(
    SAFE_DIVIDE(
      COALESCE(p.q4_qualified_pipeline_usd, 0),
      NULLIF(GREATEST(t.q4_target_revenue_usd - COALESCE(r.q4_realized_revenue_usd, 0), 0), 0)
    ),
    3
  ) AS q4_coverage_vs_remaining_gap_x,
  ROUND(SAFE_DIVIDE(COALESCE(r.attributed_booking_value_usd, 0), NULLIF(r.realized_revenue_usd, 0)), 2) AS blended_roas
FROM annual_targets t
LEFT JOIN realized_revenue r ON t.vertical = r.vertical
LEFT JOIN qualified_pipeline p ON t.vertical = p.vertical
ORDER BY realized_revenue_usd DESC;
