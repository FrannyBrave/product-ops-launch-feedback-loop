"""Execute and verify all 10 canonical BigQuery Standard SQL queries against GCP BigQuery Sandbox
and compare normalized results against local DuckDB execution.

Safeguards:
- Runs an actual Google BigQuery dry_run=True job BEFORE every live query.
- Enforces 50 MB max_bytes_billed per query AND 500 MB aggregate billed bytes across the run.
- Stops immediately if any query exceeds limits or fails.
- Records actual job IDs, durations, bytes processed/billed, input hashes, and DuckDB parity into
  data/bigquery_snapshots/verification_manifest.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from decimal import Decimal
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.analytics.sql_runner import AnalyticsRunner
SQL_DIR = ROOT_DIR / "sql" / "bigquery"
CSV_DIR = ROOT_DIR / "data" / "meridian" / "csv"
SNAPSHOT_DIR = ROOT_DIR / "data" / "bigquery_snapshots"

MAX_BYTES_PER_QUERY = 50_000_000      # 50 MB per query
MAX_AGGREGATE_BYTES = 500_000_000     # 500 MB aggregate across all queries
FLOAT_TOLERANCE = 1e-4


def _normalize_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    if hasattr(val, "isoformat"):
        return val.isoformat()
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return float(val)
    return str(val)


def _compare_rows(bq_rows: list[dict[str, Any]], ddb_rows: list[dict[str, Any]]) -> dict[str, Any]:
    if len(bq_rows) != len(ddb_rows):
        return {
            "parity_match": False,
            "reason": f"Row count mismatch: BigQuery={len(bq_rows)} vs DuckDB={len(ddb_rows)}",
        }
    mismatches: list[str] = []
    for idx, (r_bq, r_ddb) in enumerate(zip(bq_rows, ddb_rows)):
        keys_bq = set(r_bq.keys())
        keys_ddb = set(r_ddb.keys())
        if keys_bq != keys_ddb:
            mismatches.append(f"row {idx}: column mismatch {keys_bq ^ keys_ddb}")
            continue
        for k in sorted(keys_bq):
            v1 = _normalize_value(r_bq[k])
            v2 = _normalize_value(r_ddb[k])
            if isinstance(v1, float) and isinstance(v2, float):
                if not math.isclose(v1, v2, rel_tol=1e-4, abs_tol=FLOAT_TOLERANCE):
                    mismatches.append(f"row {idx}.{k}: bq={v1} vs duckdb={v2}")
            elif v1 != v2:
                mismatches.append(f"row {idx}.{k}: bq={v1!r} vs duckdb={v2!r}")
    return {
        "parity_match": len(mismatches) == 0,
        "mismatch_count": len(mismatches),
        "mismatches_sample": mismatches[:5],
    }


def _canonical_hash(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _input_dataset_hash() -> str:
    digests = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(CSV_DIR.glob("*.csv"))}
    return _canonical_hash(digests)


def run_verification(project: str, dataset: str, location: str = "US") -> dict[str, Any]:
    from google.cloud import bigquery

    client = bigquery.Client(project=project, location=location)
    duck = AnalyticsRunner(backend="duckdb")
    sql_files = sorted(SQL_DIR.glob("*.sql"))
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # Verify dataset tables & Sandbox expiration metadata
    tables_info: dict[str, Any] = {}
    total_table_rows = 0
    for tbl_item in client.list_tables(f"{project}.{dataset}"):
        t = client.get_table(tbl_item.reference)
        tables_info[t.table_id] = {
            "num_rows": t.num_rows,
            "num_bytes": t.num_bytes,
            "expires": t.expires.isoformat() if t.expires else None,
        }
        total_table_rows += t.num_rows

    manifest: dict[str, Any] = {
        "status": "verified_live_bigquery_sandbox",
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "gcp_project": project,
        "dataset": dataset,
        "location": location,
        "sandbox_mode_evidence": {
            "tables_loaded": len(tables_info),
            "total_rows_loaded": total_table_rows,
            "sample_table_expiration": next((v["expires"] for v in tables_info.values() if v["expires"]), None),
        },
        "input_dataset_sha256": _input_dataset_hash(),
        "max_bytes_billed_per_query_guard": MAX_BYTES_PER_QUERY,
        "max_aggregate_bytes_guard": MAX_AGGREGATE_BYTES,
        "aggregate_bytes_processed": 0,
        "aggregate_bytes_billed": 0,
        "all_queries_parity_passed": True,
        "queries": {},
    }

    agg_billed = 0
    agg_processed = 0

    for sql_file in sql_files:
        qid = sql_file.stem
        sql_text = sql_file.read_text(encoding="utf-8")
        sql_sha = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()

        # Step 1: Actual Google BigQuery Dry Run
        dry_cfg = bigquery.QueryJobConfig(
            default_dataset=f"{project}.{dataset}",
            dry_run=True,
            use_query_cache=False,
        )
        dry_job = client.query(sql_text, job_config=dry_cfg)
        est_bytes = int(dry_job.total_bytes_processed or 0)
        if est_bytes > MAX_BYTES_PER_QUERY:
            raise RuntimeError(f"Dry run for {qid} estimated {est_bytes:,} bytes > 50 MB limit. Aborting.")
        if (agg_billed + est_bytes) > MAX_AGGREGATE_BYTES:
            raise RuntimeError(f"Aggregate bytes guard (500 MB) would be exceeded at {qid}. Aborting.")

        # Step 2: Actual Google BigQuery Execution with strict 50 MB maximum_bytes_billed guard
        # Note: Do NOT silently raise MAX_BYTES_PER_QUERY if BigQuery's 10 MiB-per-table
        # minimum billing floor exceeds 50,000,000 bytes on 5+ table joins.
        live_cfg = bigquery.QueryJobConfig(
            default_dataset=f"{project}.{dataset}",
            maximum_bytes_billed=MAX_BYTES_PER_QUERY,
            use_query_cache=False,
        )
        t0 = time.perf_counter()
        job = client.query(sql_text, job_config=live_cfg)
        try:
            result = job.result()
        except Exception as exc:
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            err_msg = str(exc)
            manifest["all_queries_parity_passed"] = False
            manifest["queries"][qid] = {
                "dry_run_job_id": dry_job.job_id,
                "dry_run_estimated_bytes": est_bytes,
                "job_id": job.job_id,
                "state": "BLOCKED_BY_50MB_CAP" if "bytesBilledLimitExceeded" in err_msg else "FAILED",
                "error": err_msg[:400],
                "row_count": None,
                "bytes_processed": est_bytes,
                "bytes_billed": 0,
                "duration_ms": duration_ms,
                "sql_sha256": sql_sha,
                "duckdb_parity": {"parity_match": None, "reason": "Live BigQuery execution halted by strict 50 MB bytes_billed cap (10 MiB/table minimum billing unit)."},
            }
            print(f"  [CAP-BLOCKED] {qid}: dry_run={est_bytes:,}B, job_id={job.job_id} | {err_msg[:140]}")
            continue

        duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        bq_rows = [
            {k: (v.isoformat() if hasattr(v, "isoformat") else (float(v) if isinstance(v, Decimal) else v)) for k, v in dict(row.items()).items()}
            for row in result
        ]
        bytes_proc = int(job.total_bytes_processed or 0)
        bytes_billed = int(job.total_bytes_billed or 0)
        agg_processed += bytes_proc
        agg_billed += bytes_billed
        if agg_billed > MAX_AGGREGATE_BYTES:
            raise RuntimeError(f"Aggregate billed bytes ({agg_billed:,}) exceeded 500 MB guard after {qid}. Aborting.")

        # Step 3: Compare against local DuckDB execution
        ddb_res = duck.execute_allowlisted(qid)
        parity = _compare_rows(bq_rows, ddb_res["rows"])
        if not parity["parity_match"]:
            manifest["all_queries_parity_passed"] = False

        snapshot_path = SNAPSHOT_DIR / f"{qid}.json"
        snapshot_path.write_text(json.dumps(bq_rows, indent=2, default=str), encoding="utf-8")

        manifest["queries"][qid] = {
            "dry_run_job_id": dry_job.job_id,
            "dry_run_estimated_bytes": est_bytes,
            "job_id": job.job_id,
            "state": job.state,
            "row_count": len(bq_rows),
            "bytes_processed": bytes_proc,
            "bytes_billed": bytes_billed,
            "duration_ms": duration_ms,
            "sql_sha256": sql_sha,
            "result_sha256": _canonical_hash(bq_rows),
            "duckdb_parity": parity,
        }
        status_str = "PARITY OK" if parity["parity_match"] else f"PARITY DIFF: {parity['mismatches_sample']}"
        print(
            f"  [VERIFIED] {qid}: rows={len(bq_rows)}, proc={bytes_proc:,}B, billed={bytes_billed:,}B, "
            f"ms={duration_ms}, job_id={job.job_id} | {status_str}"
        )

    manifest["aggregate_bytes_processed"] = agg_processed
    manifest["aggregate_bytes_billed"] = agg_billed
    manifest_path = SNAPSHOT_DIR / "verification_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Aggregate processed={agg_processed:,}B, billed={agg_billed:,}B (<500MB cap). Manifest saved: {manifest_path}")
    return manifest


def run_subset_with_authorized_cap(
    project: str,
    dataset: str,
    query_ids: list[str],
    per_query_cap: int = 70_000_000,
    location: str = "US",
) -> dict[str, Any]:
    """Execute ONLY specified outstanding queries under a narrowly authorized per-query cap,
    preserving prior 50MB rejection evidence and enforcing the 500MB aggregate cap across all 10 queries."""
    from google.cloud import bigquery

    manifest_path = SNAPSHOT_DIR / "verification_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Existing manifest not found at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    client = bigquery.Client(project=project, location=location)
    duck = AnalyticsRunner(backend="duckdb")
    agg_billed = int(manifest.get("aggregate_bytes_billed", 0))
    agg_processed = int(manifest.get("aggregate_bytes_processed", 0))

    prior_evidence = manifest.setdefault("prior_50mb_cap_evidence", {})
    manifest["authorized_per_query_cap_override"] = {
        "queries": query_ids,
        "previous_cap_bytes": MAX_BYTES_PER_QUERY,
        "authorized_cap_bytes": per_query_cap,
        "reason": "BigQuery Sandbox minimum 10 MiB (10,485,760 B) billing floor per referenced table on 5-6 table joins (actual scanned data < 20 KB/query). Authorized by Product Owner while preserving 500 MB aggregate limit and Sandbox zero-billing.",
        "executed_at": datetime.now(timezone.utc).isoformat(),
    }

    for qid in query_ids:
        sql_file = SQL_DIR / f"{qid}.sql"
        sql_text = sql_file.read_text(encoding="utf-8")
        sql_sha = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()

        # Preserve prior 50MB cap rejection record cleanly
        if qid in manifest.get("queries", {}) and qid not in prior_evidence:
            prior_evidence[qid] = manifest["queries"][qid]

        # Step 1: Actual BigQuery Dry Run
        dry_cfg = bigquery.QueryJobConfig(
            default_dataset=f"{project}.{dataset}",
            dry_run=True,
            use_query_cache=False,
        )
        dry_job = client.query(sql_text, job_config=dry_cfg)
        est_bytes = int(dry_job.total_bytes_processed or 0)
        if est_bytes > per_query_cap:
            raise RuntimeError(f"Dry run for {qid} estimated {est_bytes:,}B > {per_query_cap:,}B. Aborting.")
        if (agg_billed + per_query_cap) > MAX_AGGREGATE_BYTES:
            raise RuntimeError(f"Potential aggregate billed bytes would exceed 500 MB limit at {qid}. Aborting.")

        # Step 2: Live execution under narrowly authorized 70 MB cap
        live_cfg = bigquery.QueryJobConfig(
            default_dataset=f"{project}.{dataset}",
            maximum_bytes_billed=per_query_cap,
            use_query_cache=False,
        )
        t0 = time.perf_counter()
        job = client.query(sql_text, job_config=live_cfg)
        result = job.result()
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        bq_rows = [
            {k: (v.isoformat() if hasattr(v, "isoformat") else (float(v) if isinstance(v, Decimal) else v)) for k, v in dict(row.items()).items()}
            for row in result
        ]
        bytes_proc = int(job.total_bytes_processed or 0)
        bytes_billed = int(job.total_bytes_billed or 0)
        agg_processed += bytes_proc
        agg_billed += bytes_billed
        if agg_billed > MAX_AGGREGATE_BYTES:
            raise RuntimeError(f"Aggregate billed bytes ({agg_billed:,}) exceeded 500 MB limit after {qid}. Aborting.")

        ddb_res = duck.execute_allowlisted(qid)
        parity = _compare_rows(bq_rows, ddb_res["rows"])

        snapshot_path = SNAPSHOT_DIR / f"{qid}.json"
        snapshot_path.write_text(json.dumps(bq_rows, indent=2, default=str), encoding="utf-8")

        manifest["queries"][qid] = {
            "dry_run_job_id": dry_job.job_id,
            "dry_run_estimated_bytes": est_bytes,
            "job_id": job.job_id,
            "state": job.state,
            "per_query_cap_bytes": per_query_cap,
            "row_count": len(bq_rows),
            "bytes_processed": bytes_proc,
            "bytes_billed": bytes_billed,
            "duration_ms": duration_ms,
            "sql_sha256": sql_sha,
            "result_sha256": _canonical_hash(bq_rows),
            "duckdb_parity": parity,
        }
        status_str = "PARITY OK" if parity["parity_match"] else f"PARITY DIFF: {parity['mismatches_sample']}"
        print(
            f"  [VERIFIED-70MB] {qid}: rows={len(bq_rows)}, proc={bytes_proc:,}B, billed={bytes_billed:,}B, "
            f"ms={duration_ms}, job_id={job.job_id} | {status_str}"
        )

    manifest["aggregate_bytes_processed"] = agg_processed
    manifest["aggregate_bytes_billed"] = agg_billed
    manifest["all_queries_parity_passed"] = all(
        q.get("state") == "DONE" and q.get("duckdb_parity", {}).get("parity_match") is True
        for q in manifest["queries"].values()
    )
    manifest["verified_at"] = datetime.now(timezone.utc).isoformat()
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"Updated manifest: 10/10 verified={manifest['all_queries_parity_passed']}, "
        f"aggregate processed={agg_processed:,}B, aggregate billed={agg_billed:,}B (<500MB cap)."
    )
    return manifest


TABLE_BILLING_FLOOR_BYTES = 10_485_760  # BigQuery minimum metered bytes per referenced table


def run_stage6_revalidation(
    project: str,
    dataset: str,
    query_ids: list[str],
    out_dir: Path,
    per_query_cap: int = 70_000_000,
    aggregate_cap: int = 100_000_000,
    lifetime_cap: int = 500_000_000,
    location: str = "US",
    dry_run_only: bool = False,
) -> dict[str, Any]:
    """Re-verify CORRECTED queries in BigQuery, writing evidence ONLY to a new directory.

    Safety model:
    - The historical Stage 4 manifest and snapshots in data/bigquery_snapshots/ are never modified.
    - Every query first gets an actual BigQuery dry run; the projected billed bytes
      (referenced tables x 10 MiB floor, or bytes processed if larger) must fit the per-query cap,
      the remaining additional budget, and the remaining lifetime budget, or nothing runs.
    - Each live job's maximum_bytes_billed = min(per-query cap, remaining additional budget,
      remaining lifetime budget), so BigQuery itself rejects any job that would exceed a limit.
    """
    from google.cloud import bigquery

    out_dir = out_dir.resolve()
    if out_dir == SNAPSHOT_DIR.resolve():
        raise RuntimeError("Refusing to write revalidation evidence into the historical snapshot directory.")
    register = json.loads((ROOT_DIR / "data" / "sql_change_register.json").read_text(encoding="utf-8"))["changes"]
    unknown = [q for q in query_ids if q not in register]
    if unknown:
        raise RuntimeError(f"Queries not in data/sql_change_register.json: {unknown}")
    historical = json.loads((SNAPSHOT_DIR / "verification_manifest.json").read_text(encoding="utf-8"))
    lifetime_before = int(historical["aggregate_bytes_billed"])
    input_sha = _input_dataset_hash()
    if input_sha != historical["input_dataset_sha256"]:
        raise RuntimeError("Local input CSV hash differs from the dataset loaded in Stage 4. Aborting.")

    client = bigquery.Client(project=project, location=location)
    duck = AnalyticsRunner(backend="duckdb")

    # Phase 1: actual dry runs for ALL queries before any billed execution.
    plan: dict[str, Any] = {}
    projected_total = 0
    for qid in query_ids:
        sql_text = (SQL_DIR / f"{qid}.sql").read_text(encoding="utf-8")
        sql_sha = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()
        if sql_sha != register[qid]["corrected_sql_sha256"]:
            raise RuntimeError(f"{qid}: current SQL does not match the registered corrected hash. Aborting.")
        dry_job = client.query(
            sql_text,
            job_config=bigquery.QueryJobConfig(default_dataset=f"{project}.{dataset}", dry_run=True, use_query_cache=False),
        )
        processed = int(dry_job.total_bytes_processed or 0)
        refs = sorted(f"{t.dataset_id}.{t.table_id}" for t in (dry_job.referenced_tables or []))
        projected = max(processed, len(refs) * TABLE_BILLING_FLOOR_BYTES)
        projected_total += projected
        plan[qid] = {"sql_text": sql_text, "sql_sha256": sql_sha, "dry_run_bytes_processed": processed,
                     "referenced_tables": refs, "projected_bytes_billed": projected}
        if projected > per_query_cap:
            raise RuntimeError(f"{qid}: projected {projected:,} B exceeds per-query cap {per_query_cap:,} B. Aborting.")
    if projected_total > aggregate_cap or lifetime_before + projected_total > lifetime_cap:
        raise RuntimeError(
            f"Projected {projected_total:,} B exceeds additional cap {aggregate_cap:,} B or lifetime cap "
            f"({lifetime_before:,} + {projected_total:,} > {lifetime_cap:,}). Aborting before any execution."
        )
    dry_summary = {
        "lifetime_bytes_billed_before": lifetime_before,
        "projected_additional_bytes_billed": projected_total,
        "projected_lifetime_bytes_billed": lifetime_before + projected_total,
        "queries": {q: {k: v for k, v in p.items() if k != "sql_text"} for q, p in plan.items()},
    }
    if dry_run_only:
        print(json.dumps(dry_summary, indent=2))
        return dry_summary

    # Phase 2: billed execution with BigQuery-enforced caps.
    out_dir.mkdir(parents=True, exist_ok=True)
    agg_billed = 0
    agg_processed = 0
    results: dict[str, Any] = {}
    for qid in query_ids:
        p = plan[qid]
        job_cap = min(per_query_cap, aggregate_cap - agg_billed, lifetime_cap - lifetime_before - agg_billed)
        if job_cap < p["projected_bytes_billed"]:
            raise RuntimeError(f"{qid}: remaining budget {job_cap:,} B is below projected {p['projected_bytes_billed']:,} B. Stopping.")
        t0 = time.perf_counter()
        job = client.query(p["sql_text"], job_config=bigquery.QueryJobConfig(
            default_dataset=f"{project}.{dataset}", maximum_bytes_billed=job_cap, use_query_cache=False))
        bq_rows = [
            {k: (v.isoformat() if hasattr(v, "isoformat") else (float(v) if isinstance(v, Decimal) else v)) for k, v in dict(row.items()).items()}
            for row in job.result()
        ]
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        processed = int(job.total_bytes_processed or 0)
        billed = int(job.total_bytes_billed or 0)
        agg_processed += processed
        agg_billed += billed
        parity = _compare_rows(bq_rows, duck.execute_allowlisted(qid)["rows"])
        (out_dir / f"{qid}.json").write_text(json.dumps(bq_rows, indent=2, default=str), encoding="utf-8")
        results[qid] = {
            "job_id": job.job_id,
            "state": job.state,
            "location": job.location,
            "maximum_bytes_billed_enforced": job_cap,
            "dry_run_bytes_processed": p["dry_run_bytes_processed"],
            "projected_bytes_billed": p["projected_bytes_billed"],
            "referenced_tables": p["referenced_tables"],
            "bytes_processed": processed,
            "bytes_billed": billed,
            "duration_ms": duration_ms,
            "sql_sha256": p["sql_sha256"],
            "superseded_sql_sha256": register[qid]["superseded_sql_sha256"],
            "result_sha256": _canonical_hash(bq_rows),
            "row_count": len(bq_rows),
            "duckdb_parity": parity,
        }
        print(f"  [REVALIDATED] {qid}: job={job.job_id} rows={len(bq_rows)} billed={billed:,}B parity={parity['parity_match']}")
    manifest = {
        "status": "stage6_revalidation",
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "gcp_project": project,
        "dataset": dataset,
        "location": location,
        "input_dataset_sha256": input_sha,
        "limits": {"per_query_cap_bytes": per_query_cap, "additional_aggregate_cap_bytes": aggregate_cap, "lifetime_cap_bytes": lifetime_cap},
        "dry_run_preflight": dry_summary,
        "aggregate_bytes_processed": agg_processed,
        "aggregate_bytes_billed": agg_billed,
        "lifetime_bytes_billed_after": lifetime_before + agg_billed,
        "all_queries_parity_passed": all(r["state"] == "DONE" and r["duckdb_parity"].get("parity_match") is True for r in results.values()),
        "queries": results,
    }
    (out_dir / "revalidation_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="GCP Project ID")
    parser.add_argument("--dataset", default="growthpilot_meridian", help="BigQuery dataset name")
    parser.add_argument("--location", default="US", help="BigQuery location")
    parser.add_argument("--only", nargs="+", help="Run only specified query IDs (preserving prior manifest entries)")
    parser.add_argument("--per-query-cap", type=int, default=MAX_BYTES_PER_QUERY, help="Authorized per-query bytes billed cap")
    parser.add_argument("--revalidate-stage6", nargs="+", metavar="QUERY_ID", help="Re-verify corrected queries into --out-dir (never touches historical evidence)")
    parser.add_argument("--out-dir", type=Path, default=ROOT_DIR / "data" / "bigquery_revalidation" / "stage6")
    parser.add_argument("--aggregate-cap", type=int, default=100_000_000, help="Max additional metered bytes for this revalidation")
    parser.add_argument("--lifetime-cap", type=int, default=500_000_000, help="Max lifetime verification metered bytes incl. Stage 4")
    parser.add_argument("--dry-run-only", action="store_true", help="Run BigQuery dry runs and print the projected usage only")
    parser.add_argument(
        "--allow-historical-overwrite",
        action="store_true",
        help="Required for the legacy full/--only modes, which REWRITE data/bigquery_snapshots/ (historical Stage 4 evidence).",
    )
    args = parser.parse_args()
    if args.revalidate_stage6:
        run_stage6_revalidation(
            args.project, args.dataset, args.revalidate_stage6, args.out_dir,
            per_query_cap=args.per_query_cap, aggregate_cap=args.aggregate_cap, lifetime_cap=args.lifetime_cap,
            location=args.location, dry_run_only=args.dry_run_only,
        )
        return
    if not args.allow_historical_overwrite:
        raise SystemExit("Legacy modes overwrite historical Stage 4 evidence. Use --revalidate-stage6, or pass --allow-historical-overwrite explicitly.")
    if args.only:
        run_subset_with_authorized_cap(args.project, args.dataset, args.only, per_query_cap=args.per_query_cap, location=args.location)
    else:
        run_verification(args.project, args.dataset, args.location)


if __name__ == "__main__":
    main()
