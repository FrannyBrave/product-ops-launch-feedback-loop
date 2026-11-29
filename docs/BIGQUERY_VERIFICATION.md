# Google BigQuery Sandbox Verification & SQL Parity Evidence

> **Dataset:** `growthpilot_meridian` (US) · **Tables Loaded:** 17 relational tables (`2,282` synthetic Meridian Travel Media rows)  
> **Billing Status:** Google Cloud billing **disabled** — directly confirmed after Stage 6: the Product Owner ran `gcloud billing projects describe growthpilot-ai-demo` after the Stage 6 revalidation, and the Google Cloud CLI reported `billingEnabled: false` with an empty `billingAccountName`. (Earlier automated checks could only observe HTTP `403` from the Cloud Billing API, which is not enabled on the project, plus the Sandbox 60-day auto-expiration.)  
> **Execution Summary (historical, Stage 4):** **10/10** canonical BigQuery Standard SQL queries executed with 0 row differences against local DuckDB (`161,045 B` processed, `367,001,600 B` metered billed < `500 MB` aggregate limit).  
> **Current Status (Stage 6):** Queries `01_qualified_pipeline_coverage` and `09_revenue_forecast_scenarios` were **corrected after** this verification (see [`data/sql_change_register.json`](../data/sql_change_register.json)). The Stage 4 evidence below applies only to their **superseded** SQL versions. The corrected versions were **re-verified in BigQuery Sandbox on 2026-11-29** (jobs `710712a8-bf71-406b-a778-c796888c43c1`, `e3c37336-76b8-4500-8d5d-4e3b2b154918`; evidence in [`data/bigquery_revalidation/stage6/`](../data/bigquery_revalidation/stage6/); details in [`BIGQUERY_REVALIDATION_PLAN.md`](BIGQUERY_REVALIDATION_PLAN.md)). **Current status: 10/10 verified.** At runtime the app re-checks every query's SQL and input-data hashes against both manifests before showing a "verified" badge. **Cumulative metered bytes: 450,887,680 B** (Stage 4 367,001,600 + Stage 6 83,886,080). Billing state was directly confirmed by the Product Owner via the Google Cloud CLI after the Stage 6 revalidation (see the header).

---

## 1. Sandbox Configuration & Data Load Evidence

All 17 synthetic CSV tables generated deterministically (`seed=42`, `input_dataset_sha256: 71e226252a78a8b70c3d7ab266ea1a05657b44d6d7801405d0a387ea542fc0a5`) were batch-loaded directly into BigQuery Sandbox via [`scripts/load_bigquery.py`](../scripts/load_bigquery.py) using explicit `bigquery.SchemaField` definitions (no Cloud Storage buckets, no DML statements, no paid services):

| Table | Rows | Explicit Columns | Table | Rows | Explicit Columns |
|---|---:|---:|---|---:|---:|
| `advertiser_accounts` | 45 | 10 | `audience_segments` | 12 | 9 |
| `account_contacts` | 110 | 7 | `search_booking_demand` | 144 | 6 |
| `buying_signals` | 155 | 8 | `campaigns` | 55 | 12 |
| `growth_experiments` | 8 | 15 | `creative_asset_requirements` | 220 | 7 |
| `outreach_activities` | 267 | 10 | `campaign_launch_events` | 250 | 5 |
| `meetings` | 53 | 8 | `campaign_delivery_daily` | 419 | 9 |
| `sales_opportunities` | 80 | 11 | `product_opportunities` | 12 | 10 |
| `opportunity_stage_history` | 357 | 5 | `customer_feedback` | 35 | 13 |
| `revenue_targets` | 60 | 6 | **Total** | **2,282** | **151** |

- **Sandbox Auto-Expiration Proof:** Every table automatically received a 60-day Sandbox expiration timestamp (`2027-01-28T09:09Z`–`09:10Z` from `2026-11-29`).

---

## 2. Guardrail Discipline: Original 50 MB Rejection & Authorized 70 MB Override

Every query ran an actual BigQuery `dry_run=True` pre-check before live execution. Under the initial `50,000,000`-byte per-query `maximum_bytes_billed` guardrail:
- **7/10 queries (`02`, `03`, `04`, `05`, `07`, `08`, `09`)** executed immediately under `50 MB` (`110,391 B` processed, `188,743,680 B` billed).
- **3/10 queries (`01`, `06`, `10`)** passed BigQuery dry-run (`17,922 B`, `19,717 B`, `13,015 B` scanned) but were halted by `bytesBilledLimitExceeded` (`52,428,800 B` for 5-table Query `01`; `62,914,560 B` for 6-table Queries `06` and `10`) because **BigQuery enforces a minimum 10 MiB (`10,485,760 B`) metered billing floor per referenced table**.
- Limits were **not** silently increased. All three original rejection Job IDs (`22f66a72-f748-4c71-8ef6-fa38fd8a1d3e`, `0cf04134-02c2-4e4d-9bb3-c15cac4cf83a`, `4aba7d0e-596a-4f5b-92f1-349f461c379c`) are preserved in [`data/bigquery_snapshots/verification_manifest.json`](../data/bigquery_snapshots/verification_manifest.json).
- After explicit Product Owner authorization of a `70,000,000`-byte per-query cap for Queries `01`, `06`, and `10` ONLY (keeping the `500,000,000`-byte aggregate cap and Sandbox zero-billing unchanged, and without rerunning the 7 verified queries), Cloud Billing API was reconfirmed disabled (`HTTP 403`) and all three remaining queries executed live with 100% DuckDB parity.

---

## 3. All 10 Canonical BigQuery Queries — Execution & Parity Evidence

| # | Query File | Per-Query Cap | BigQuery Job ID | Rows | Bytes Processed | Metered Bytes Billed | Duration | DuckDB Parity |
|---|---|---:|---|---:|---:|---:|---:|---|
| 01 | `sql/bigquery/01_qualified_pipeline_coverage.sql` | 70 MB | `77ca395c-426c-4b14-baa9-a7ca64e83bfd` | 5 | 17,922 B | 52,428,800 B | 815.3 ms | **Match (0 diffs)** |
| 02 | `sql/bigquery/02_funnel_stage_conversion.sql` | 50 MB | `8e75a70f-c4e7-46d0-aec2-68325de81da2` | 5 | 14,382 B | 20,971,520 B | 720.9 ms | **Match (0 diffs)** |
| 03 | `sql/bigquery/03_stalled_opportunities_and_velocity.sql` | 50 MB | `1c724675-2e96-45d7-ba3a-54f9090e5c19` | 14 | 25,105 B | 31,457,280 B | 686.4 ms | **Match (0 diffs)** |
| 04 | `sql/bigquery/04_signed_to_live_bottlenecks.sql` | 50 MB | `b299d157-03c0-4d0c-a2d9-f6e7f58b40b5` | 5 | 13,347 B | 31,457,280 B | 954.2 ms | **Match (0 diffs)** |
| 05 | `sql/bigquery/05_advertiser_spend_and_expansion.sql` | 50 MB | `1261474c-4e4d-460b-8623-006f0e5d6ea2` | 21 | 15,222 B | 31,457,280 B | 884.9 ms | **Match (0 diffs)** |
| 06 | `sql/bigquery/06_account_segmentation_and_demand_gaps.sql` | 70 MB | `a9183dcc-aac5-4104-95c0-9646a9aac7f9` | 45 | 19,717 B | 62,914,560 B | 684.0 ms | **Match (0 diffs)** |
| 07 | `sql/bigquery/07_campaign_performance_benchmarks.sql` | 50 MB | `5df4b6e8-b7d7-4b2a-bfbf-4774e47ae153` | 12 | 30,022 B | 31,457,280 B | 525.0 ms | **Match (0 diffs)** |
| 08 | `sql/bigquery/08_experiment_channel_outcomes.sql` | 50 MB | `21de1a08-66ee-4212-aef3-663cfc2cefaf` | 8 | 1,228 B | 10,485,760 B | 720.3 ms | **Match (0 diffs)** |
| 09 | `sql/bigquery/09_revenue_forecast_scenarios.sql` | 50 MB | `a66eff9c-ec9f-4f2e-a905-430a7111135b` | 12 | 11,085 B | 31,457,280 B | 684.6 ms | **Match (0 diffs)** |
| 10 | `sql/bigquery/10_product_feedback_revenue_impact.sql` | 70 MB | `50223562-18ea-422d-b9c8-1692037321e7` | 12 | 13,015 B | 62,914,560 B | 682.9 ms | **Match (0 diffs)** |
| **Total** | **10 Canonical Queries** | **500 MB Agg** | — | **139** | **161,045 B** | **367,001,600 B** | — | **10/10 Verified** |

---

## 4. BigQuery Standard SQL vs. Local DuckDB Execution

- **Canonical Warehouse SQL:** Stored verbatim in `sql/bigquery/*.sql` using BigQuery Standard SQL (`SAFE_DIVIDE`, `DATE_DIFF(end, start, DAY)`, `CAST(... AS STRING)`, CTEs, window functions).
- **Local DuckDB Compatibility Layer:** In [`backend/analytics/sql_runner.py`](../backend/analytics/sql_runner.py), DuckDB defines a `safe_divide(a, b)` macro and translates `DATE_DIFF(end, start, DAY)` → `date_diff('day', start, end)` and `AS STRING` → `AS VARCHAR` without altering query semantics.
- **Parity Normalization:** [`scripts/run_bigquery_queries.py`](../scripts/run_bigquery_queries.py) normalizes `Decimal`/float values (tolerance `rel_tol=1e-4, abs_tol=1e-4`), ISO dates, booleans, and column sets, confirming **0 mismatches across all 139 output rows**.
- **Public Demo Security:** The hosted public demo executes exclusively on local read-only DuckDB (`PUBLIC_DEMO_LOCK=true`, `ANALYTICS_BACKEND=duckdb`) with **zero GCP credentials** on the server, while transparently displaying each query's verified BigQuery Standard SQL and Sandbox Job ID in the UI SQL Inspector.

---

## 5. Independent Reproduction on Your Own BigQuery Sandbox Project

> **Note:** BigQuery Sandbox tables automatically expire after 60 days. To reproduce against your own free GCP Sandbox project (requires `gcloud auth application-default login` with BigQuery Sandbox enabled; no credit card required):

```bash
pip install -r backend/requirements.txt
python data/generate_synthetic_data.py
python scripts/load_bigquery.py --project YOUR_SANDBOX_PROJECT --dataset growthpilot_meridian --location US
python scripts/run_bigquery_queries.py --project YOUR_SANDBOX_PROJECT --dataset growthpilot_meridian --location US --only 02_funnel_stage_conversion 03_stalled_opportunities_and_velocity 04_signed_to_live_bottlenecks 05_advertiser_spend_and_expansion 07_campaign_performance_benchmarks 08_experiment_channel_outcomes 09_revenue_forecast_scenarios
```
*(For Queries `01`, `06`, and `10`, pass `--per-query-cap 70000000` to accommodate BigQuery's 10 MiB-per-table minimum billing unit.)*
