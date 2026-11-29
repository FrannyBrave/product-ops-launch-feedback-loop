-- 10_product_feedback_revenue_impact.sql
-- BigQuery Standard SQL: Product opportunities ranked by RICE and linked distinct-account revenue exposure
WITH account_open_pipeline AS (
  SELECT
    account_id,
    SUM(amount_usd) AS open_pipeline_usd
  FROM sales_opportunities
  WHERE stage NOT IN ('Closed Won', 'Closed Lost')
  GROUP BY account_id
),
account_trailing_spend AS (
  SELECT
    c.account_id,
    SUM(d.spend_usd) AS trailing_spend_usd
  FROM campaigns c
  JOIN campaign_delivery_daily d ON c.campaign_id = d.campaign_id
  GROUP BY c.account_id
),
account_revenue AS (
  SELECT
    a.account_id,
    COALESCE(p.open_pipeline_usd, 0.0) AS open_pipeline_usd,
    COALESCE(s.trailing_spend_usd, 0.0) AS trailing_spend_usd
  FROM advertiser_accounts a
  LEFT JOIN account_open_pipeline p ON a.account_id = p.account_id
  LEFT JOIN account_trailing_spend s ON a.account_id = s.account_id
),
opp_accounts AS (
  SELECT DISTINCT
    f.product_opp_id,
    f.account_id
  FROM customer_feedback f
  WHERE f.product_opp_id IS NOT NULL AND f.product_opp_id != ''
),
opp_feedback_counts AS (
  SELECT
    product_opp_id,
    COUNT(*) AS feedback_mentions,
    COUNT(DISTINCT account_id) AS distinct_accounts
  FROM customer_feedback
  WHERE product_opp_id IS NOT NULL AND product_opp_id != ''
  GROUP BY product_opp_id
),
opp_revenue AS (
  SELECT
    oa.product_opp_id,
    SUM(ar.open_pipeline_usd) AS linked_open_pipeline_usd,
    SUM(ar.trailing_spend_usd) AS linked_trailing_spend_usd
  FROM opp_accounts oa
  JOIN account_revenue ar ON oa.account_id = ar.account_id
  GROUP BY oa.product_opp_id
)
SELECT
  p.product_opp_id,
  p.title,
  p.product_area,
  p.status,
  CAST(p.target_release AS STRING) AS target_release,
  p.reach,
  p.impact,
  p.confidence,
  p.effort,
  ROUND(SAFE_DIVIDE(p.reach * p.impact * p.confidence, p.effort), 2) AS rice_score,
  COALESCE(fc.feedback_mentions, 0) AS feedback_mentions,
  COALESCE(fc.distinct_accounts, 0) AS distinct_accounts,
  ROUND(COALESCE(r.linked_open_pipeline_usd, 0.0), 2) AS linked_open_pipeline_usd,
  ROUND(COALESCE(r.linked_trailing_spend_usd, 0.0), 2) AS linked_trailing_spend_usd,
  ROUND(COALESCE(r.linked_open_pipeline_usd, 0.0) + COALESCE(r.linked_trailing_spend_usd, 0.0), 2) AS total_revenue_exposure_usd
FROM product_opportunities p
LEFT JOIN opp_feedback_counts fc ON p.product_opp_id = fc.product_opp_id
LEFT JOIN opp_revenue r ON p.product_opp_id = r.product_opp_id
ORDER BY total_revenue_exposure_usd DESC, rice_score DESC, p.product_opp_id ASC;
