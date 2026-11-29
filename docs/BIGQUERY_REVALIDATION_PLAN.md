# BigQuery Revalidation Plan for Stage 6 Corrected Queries (Proposed — Not Executed)

**Status:** No BigQuery request was made during Stage 6. Google Cloud billing was not touched. This plan needs
separate Product Owner authorization before anything runs.

## 1. Scope

Only the two canonical queries changed in Stage 6 need re-verification
(register: [`data/sql_change_register.json`](../data/sql_change_register.json)):

| Query | Finding | Superseded SQL SHA-256 (verified in Stage 4) | Corrected SQL SHA-256 (current) | Historical Job |
|---|---|---|---|---|
| `01_qualified_pipeline_coverage` | F-01 Q4 coverage definition | `2446ea64…8d4080` | `eab0bb08…75a5da` | `77ca395c-426c-4b14-baa9-a7ca64e83bfd` |
| `09_revenue_forecast_scenarios` | F-07 bookings vs. delivered separation, out-of-period months | `aabeab7f…a67166` | `c4ef45ea…255644` | `a66eff9c-ec9f-4f2e-a905-430a7111135b` |

The other 8 queries are unchanged. At runtime they still match the historical SQL and input-data hashes and show
as **verified (current)**. The app labels queries `01` and `09` *"Corrected Query — Pending Renewed BigQuery
Verification"*. Historical evidence in `data/bigquery_snapshots/` stays unchanged, and it applies only to the
superseded SQL versions.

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
- A follow-up code change can then teach `verification_status()` to accept the revalidation manifest, so that `01` and `09` show as verified again. That change and its commit are separate from the revalidation run.
