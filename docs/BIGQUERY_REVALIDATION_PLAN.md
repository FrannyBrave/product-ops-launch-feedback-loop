# BigQuery Revalidation for Stage 6 Corrected Queries — Executed 2026-11-29

**Status:** Executed under Product Owner authorization (project `growthpilot-ai-demo`, dataset `growthpilot_meridian`,
US). Only queries `01` and `09` ran. Limits: 70,000,000 B per query, 100,000,000 B additional, 500,000,000 B lifetime.
No other BigQuery queries, no project changes, and no Claude calls. Results are in section 7; the original plan follows.

## 1. Scope

Only the two canonical queries changed in Stage 6 needed re-verification
(register: [`data/sql_change_register.json`](../data/sql_change_register.json)):

| Query | Finding | Superseded SQL SHA-256 (verified in Stage 4) | Corrected SQL SHA-256 (current) | Historical Job |
|---|---|---|---|---|
| `01_qualified_pipeline_coverage` | F-01 Q4 coverage definition | `2446ea64…8d4080` | `eab0bb08…75a5da` | `77ca395c-426c-4b14-baa9-a7ca64e83bfd` |
| `09_revenue_forecast_scenarios` | F-07 bookings vs. delivered separation, out-of-period months | `aabeab7f…a67166` | `c4ef45ea…255644` | `a66eff9c-ec9f-4f2e-a905-430a7111135b` |

The other 8 queries are unchanged and remain verified by Stage 4 evidence. Historical evidence in
`data/bigquery_snapshots/` stays unchanged and applies only to the superseded versions of `01` and `09`.

## 2. Estimated metered bytes

BigQuery bills at least 10 MiB (10,485,760 B) per referenced table. Actual scanned data is under 30 KB per query.

| Query | Referenced tables | Estimated bytes billed | Historical billed (superseded version) |
|---|---|---|---|
| `01` (corrected) | `campaign_delivery_daily`, `campaigns`, `advertiser_accounts`, `sales_opportunities`, `revenue_targets` (5) | ≈ **52,428,800 B** | 52,428,800 B |
| `09` (corrected) | `campaign_delivery_daily`, `revenue_targets`, `sales_opportunities` (3) | ≈ **31,457,280 B** | 31,457,280 B |
| **Total** | | ≈ **83,886,080 B (~84 MB)** | |

Dry runs are not billed. Sandbox free-tier usage before this plan: 367,001,600 B (Stage 4).

## 3. Proposed limits

- **Per-query cap:** 70,000,000 B (`01` needs > 52.4 MB; the same 70 MB override as Stage 4).
- **Aggregate cap for this revalidation:** 100,000,000 B. The script aborts before executing if the next query could exceed it.
- **Billing:** stays disabled (Sandbox). Abort if the project shows an attached billing account.

## 4. Preconditions

1. The Sandbox tables in `growthpilot_meridian` still exist. The recorded sample expiration was `2027-01-28`. If they have expired, reload with `scripts/load_bigquery.py` (load jobs are free) and confirm the input-data hash matches `71e22625…fc0a5`.
2. The current SQL hash for each query matches `corrected_sql_sha256` in the register (the script enforces this).
3. Run from a maintainer machine with `gcloud auth application-default login`. Never from the public deployment.

## 5. Command (non-destructive mode added in Stage 6)

```bash
.venv/bin/python scripts/run_bigquery_queries.py --project <your-sandbox-project> \
  --revalidate-stage6 01_qualified_pipeline_coverage 09_revenue_forecast_scenarios \
  --per-query-cap 70000000 --aggregate-cap 100000000 \
  --out-dir data/bigquery_revalidation/stage6
```

This mode writes **only** to `data/bigquery_revalidation/stage6/`: per-query snapshots plus
`revalidation_manifest.json` with job IDs, bytes, the new and superseded SQL hashes, and DuckDB parity. It refuses
to write into `data/bigquery_snapshots/`. The legacy full and `--only` modes now refuse to run without
`--allow-historical-overwrite`, because they rewrite historical evidence.

## 6. Acceptance criteria and follow-up

- Both jobs finish `DONE`, with `duckdb_parity.parity_match = true` and aggregate billed ≤ 100 MB.
- `verification_status()` accepts the revalidation manifest as a second evidence source. It still requires an exact match on the current SQL hash and input-data hash, so any later edit removes the badge again.

## 7. Execution record (2026-11-29)

### Preflight
- **Billing:** `cloudbilling.googleapis.com/v1/projects/growthpilot-ai-demo/billingInfo` returned **HTTP 403** (Cloud Billing API not enabled on the project), the same as Stage 4. Enabling that API would modify the project, so it was not done. Billing-disabled status is therefore **inferred**, not read directly: the dataset carries the Sandbox-enforced 60-day default table expiration (`5,184,000,000 ms`), and all 17 tables expire on `2027-01-28`. Even with billing enabled, the ~84 MB usage would fall within the BigQuery free tier.
- **Post-run direct billing confirmation (Product Owner):** the Product Owner ran `gcloud billing projects describe growthpilot-ai-demo` after the Stage 6 revalidation, and the Google Cloud CLI reported `billingEnabled: false` with an empty `billingAccountName`:
  ```
  billingAccountName: ''
  billingEnabled: false
  name: projects/growthpilot-ai-demo/billingInfo
  projectId: growthpilot-ai-demo
  ```
  This is direct confirmation, unlike the agent's HTTP 403 above (no API access to billing state). The agent made no further cloud requests for this check.
- **Dataset integrity:** 17 tables, 2,282 rows; every table's row count equals its CSV; no table was modified after the Stage 4 load (latest modification `2026-11-29T09:10:29Z`, before Stage 4 verification at `19:24:40Z`). Local input hash `71e22625…fc0a5` equals the Stage 4 manifest.
- **SQL hashes:** both corrected files match `corrected_sql_sha256` in the register.
- **Actual dry runs (not billed):** `01` 21,914 B processed, 5 referenced tables → projected 52,428,800 B billed; `09` 11,085 B, 3 tables → 31,457,280 B. Projected additional 83,886,080 B; projected lifetime 450,887,680 B. All within limits.
- **Budget enforcement:** each job's BigQuery-enforced `maximum_bytes_billed` = min(per-query cap, remaining additional budget, remaining lifetime budget): 70,000,000 B for `01` and 47,571,200 B for `09`.

### Results

| | `01_qualified_pipeline_coverage` | `09_revenue_forecast_scenarios` |
|---|---|---|
| Job ID | `710712a8-bf71-406b-a778-c796888c43c1` | `e3c37336-76b8-4500-8d5d-4e3b2b154918` |
| State / location | DONE / US | DONE / US |
| SQL SHA-256 | `eab0bb08…75a5da` | `c4ef45ea…255644` |
| Result SHA-256 | `546f5a72…4719a2` | `72c8372b…caca60` |
| Rows | 5 | 14 |
| Bytes processed / billed | 21,914 / **52,428,800** | 11,085 / **31,457,280** |
| Duration | 1,201.1 ms | 892.1 ms |
| DuckDB parity | 0 mismatches (also 0 at 1e-9) | 0 mismatches (also 0 at 1e-9) |

**Totals:** 32,999 B processed; **83,886,080 B** additional metered; **450,887,680 B** lifetime (Stage 4 + Stage 6).

**Independent source-record check of the BigQuery outputs** (pure Python over the CSVs): Q4-closing qualified pipeline
**$340,000**; coverage vs. full Q4 target **0.1549x** (≈0.155x); coverage vs. remaining Q4 gap **0.2088x** (≈0.209x);
qualified pipeline closing in 2027 **$1,516,000**; weighted open bookings outside the 2026 target period **$913,500**
(Jan 2027 $860,700 + Feb 2027 $52,800). No discrepancies.

**Evidence files:** `data/bigquery_revalidation/stage6/revalidation_manifest.json`, `01_qualified_pipeline_coverage.json`,
`09_revenue_forecast_scenarios.json`. `python -m evals.verify_bigquery_evidence` re-checks them offline.
