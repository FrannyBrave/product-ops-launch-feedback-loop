-- 08_experiment_channel_outcomes.sql
-- BigQuery Standard SQL: Experiment registry outcomes with design-type classification and lift calculations
SELECT
  experiment_id,
  name,
  channel,
  design_type,
  status,
  primary_metric,
  control_n,
  control_conv,
  ROUND(SAFE_DIVIDE(control_conv, control_n), 4) AS control_rate,
  treatment_n,
  treatment_conv,
  ROUND(SAFE_DIVIDE(treatment_conv, treatment_n), 4) AS treatment_rate,
  ROUND(SAFE_DIVIDE(treatment_conv, treatment_n) - SAFE_DIVIDE(control_conv, control_n), 4) AS absolute_lift,
  ROUND(
    SAFE_DIVIDE(
      SAFE_DIVIDE(treatment_conv, treatment_n) - SAFE_DIVIDE(control_conv, control_n),
      SAFE_DIVIDE(control_conv, control_n)
    ),
    4
  ) AS relative_lift,
  CASE WHEN design_type = 'observational' THEN TRUE ELSE FALSE END AS causal_claim_blocked
FROM growth_experiments
ORDER BY start_date DESC;
