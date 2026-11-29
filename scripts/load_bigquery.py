"""Load synthetic Meridian Travel Media CSV tables into Google BigQuery Sandbox
using explicit schemas for all 17 relational tables.

Compatible with BigQuery Sandbox (batch CSV load only; no DML, no Cloud Storage
buckets, no paid billing required). Never overwrites unrelated datasets.

Usage:
    python scripts/load_bigquery.py --project growthpilot-ai-demo --dataset growthpilot_meridian
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
CSV_DIR = ROOT_DIR / "data" / "meridian" / "csv"

# Explicit BigQuery schemas for all 17 Meridian tables (name, BQ_TYPE, mode)
TABLE_SCHEMAS: dict[str, list[tuple[str, str, str]]] = {
    "advertiser_accounts": [
        ("account_id", "STRING", "REQUIRED"),
        ("account_name", "STRING", "REQUIRED"),
        ("vertical", "STRING", "REQUIRED"),
        ("annual_media_potential_usd", "FLOAT64", "REQUIRED"),
        ("icp_tier", "STRING", "REQUIRED"),
        ("region", "STRING", "REQUIRED"),
        ("account_status", "STRING", "REQUIRED"),
        ("primary_segment_id", "STRING", "REQUIRED"),
        ("owner_rep", "STRING", "REQUIRED"),
        ("hq_market", "STRING", "REQUIRED"),
    ],
    "account_contacts": [
        ("contact_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("full_name", "STRING", "REQUIRED"),
        ("role_title", "STRING", "REQUIRED"),
        ("buying_role", "STRING", "REQUIRED"),
        ("synthetic_email", "STRING", "REQUIRED"),
        ("linkedin_handle", "STRING", "REQUIRED"),
    ],
    "buying_signals": [
        ("signal_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("segment_id", "STRING", "REQUIRED"),
        ("signal_type", "STRING", "REQUIRED"),
        ("signal_date", "DATE", "REQUIRED"),
        ("evidence_text", "STRING", "REQUIRED"),
        ("strength_score", "INT64", "REQUIRED"),
        ("source_tag", "STRING", "REQUIRED"),
    ],
    "growth_experiments": [
        ("experiment_id", "STRING", "REQUIRED"),
        ("name", "STRING", "REQUIRED"),
        ("channel", "STRING", "REQUIRED"),
        ("design_type", "STRING", "REQUIRED"),
        ("hypothesis", "STRING", "REQUIRED"),
        ("primary_metric", "STRING", "REQUIRED"),
        ("start_date", "DATE", "REQUIRED"),
        ("end_date", "DATE", "REQUIRED"),
        ("status", "STRING", "REQUIRED"),
        ("control_label", "STRING", "REQUIRED"),
        ("treatment_label", "STRING", "REQUIRED"),
        ("control_n", "INT64", "REQUIRED"),
        ("control_conv", "INT64", "REQUIRED"),
        ("treatment_n", "INT64", "REQUIRED"),
        ("treatment_conv", "INT64", "REQUIRED"),
    ],
    "outreach_activities": [
        ("outreach_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("contact_id", "STRING", "REQUIRED"),
        ("experiment_id", "STRING", "NULLABLE"),
        ("channel", "STRING", "REQUIRED"),
        ("variant", "STRING", "REQUIRED"),
        ("sent_date", "DATE", "REQUIRED"),
        ("replied", "BOOL", "REQUIRED"),
        ("approval_status", "STRING", "REQUIRED"),
        ("owner_rep", "STRING", "REQUIRED"),
    ],
    "meetings": [
        ("meeting_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("outreach_id", "STRING", "NULLABLE"),
        ("contact_id", "STRING", "REQUIRED"),
        ("meeting_date", "DATE", "REQUIRED"),
        ("channel_source", "STRING", "REQUIRED"),
        ("qualified_flag", "BOOL", "REQUIRED"),
        ("owner_rep", "STRING", "REQUIRED"),
    ],
    "sales_opportunities": [
        ("opp_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("opp_name", "STRING", "REQUIRED"),
        ("opp_type", "STRING", "REQUIRED"),
        ("stage", "STRING", "REQUIRED"),
        ("amount_usd", "FLOAT64", "REQUIRED"),
        ("created_date", "DATE", "REQUIRED"),
        ("close_date", "DATE", "REQUIRED"),
        ("owner_rep", "STRING", "REQUIRED"),
        ("is_won", "BOOL", "REQUIRED"),
        ("probability", "FLOAT64", "REQUIRED"),
    ],
    "opportunity_stage_history": [
        ("history_id", "STRING", "REQUIRED"),
        ("opp_id", "STRING", "REQUIRED"),
        ("stage_name", "STRING", "REQUIRED"),
        ("entered_at", "DATE", "REQUIRED"),
        ("exited_at", "DATE", "NULLABLE"),
    ],
    "revenue_targets": [
        ("target_id", "STRING", "REQUIRED"),
        ("month_start", "DATE", "REQUIRED"),
        ("quarter", "STRING", "REQUIRED"),
        ("vertical", "STRING", "REQUIRED"),
        ("target_revenue_usd", "FLOAT64", "REQUIRED"),
        ("target_pipeline_usd", "FLOAT64", "REQUIRED"),
    ],
    "audience_segments": [
        ("segment_id", "STRING", "REQUIRED"),
        ("segment_name", "STRING", "REQUIRED"),
        ("travel_vertical", "STRING", "REQUIRED"),
        ("origin_region", "STRING", "REQUIRED"),
        ("intent_window", "STRING", "REQUIRED"),
        ("benchmark_cpm", "FLOAT64", "REQUIRED"),
        ("benchmark_ctr", "FLOAT64", "REQUIRED"),
        ("benchmark_cvr", "FLOAT64", "REQUIRED"),
        ("avg_booking_value_usd", "FLOAT64", "REQUIRED"),
    ],
    "search_booking_demand": [
        ("demand_id", "STRING", "REQUIRED"),
        ("segment_id", "STRING", "REQUIRED"),
        ("month_start", "DATE", "REQUIRED"),
        ("monthly_searches", "INT64", "REQUIRED"),
        ("monthly_bookings", "INT64", "REQUIRED"),
        ("yoy_search_growth", "FLOAT64", "REQUIRED"),
    ],
    "campaigns": [
        ("campaign_id", "STRING", "REQUIRED"),
        ("opp_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("segment_id", "STRING", "REQUIRED"),
        ("campaign_name", "STRING", "REQUIRED"),
        ("status", "STRING", "REQUIRED"),
        ("booked_budget_usd", "FLOAT64", "REQUIRED"),
        ("signed_date", "DATE", "REQUIRED"),
        ("target_launch_date", "DATE", "REQUIRED"),
        ("actual_launch_date", "DATE", "NULLABLE"),
        ("end_date", "DATE", "REQUIRED"),
        ("owner_ad_ops", "STRING", "REQUIRED"),
    ],
    "creative_asset_requirements": [
        ("asset_id", "STRING", "REQUIRED"),
        ("campaign_id", "STRING", "REQUIRED"),
        ("asset_type", "STRING", "REQUIRED"),
        ("status", "STRING", "REQUIRED"),
        ("due_date", "DATE", "REQUIRED"),
        ("completed_date", "DATE", "NULLABLE"),
        ("blocker_reason", "STRING", "NULLABLE"),
    ],
    "campaign_launch_events": [
        ("event_id", "STRING", "REQUIRED"),
        ("campaign_id", "STRING", "REQUIRED"),
        ("milestone", "STRING", "REQUIRED"),
        ("event_timestamp", "TIMESTAMP", "REQUIRED"),
        ("owner_team", "STRING", "REQUIRED"),
    ],
    "campaign_delivery_daily": [
        ("delivery_id", "STRING", "REQUIRED"),
        ("campaign_id", "STRING", "REQUIRED"),
        ("segment_id", "STRING", "REQUIRED"),
        ("report_date", "DATE", "REQUIRED"),
        ("impressions", "INT64", "REQUIRED"),
        ("clicks", "INT64", "REQUIRED"),
        ("conversions", "INT64", "REQUIRED"),
        ("spend_usd", "FLOAT64", "REQUIRED"),
        ("attributed_booking_value_usd", "FLOAT64", "REQUIRED"),
    ],
    "product_opportunities": [
        ("product_opp_id", "STRING", "REQUIRED"),
        ("title", "STRING", "REQUIRED"),
        ("product_area", "STRING", "REQUIRED"),
        ("summary", "STRING", "REQUIRED"),
        ("reach", "INT64", "REQUIRED"),
        ("impact", "FLOAT64", "REQUIRED"),
        ("confidence", "FLOAT64", "REQUIRED"),
        ("effort", "FLOAT64", "REQUIRED"),
        ("status", "STRING", "REQUIRED"),
        ("target_release", "STRING", "REQUIRED"),
    ],
    "customer_feedback": [
        ("feedback_id", "STRING", "REQUIRED"),
        ("account_id", "STRING", "REQUIRED"),
        ("product_opp_id", "STRING", "NULLABLE"),
        ("submitted_by", "STRING", "REQUIRED"),
        ("submitted_by_team", "STRING", "REQUIRED"),
        ("feedback_type", "STRING", "REQUIRED"),
        ("product_area", "STRING", "REQUIRED"),
        ("urgency", "STRING", "REQUIRED"),
        ("escalate_now", "BOOL", "REQUIRED"),
        ("needs_clarification", "BOOL", "REQUIRED"),
        ("clarifying_question", "STRING", "NULLABLE"),
        ("feedback_text", "STRING", "REQUIRED"),
        ("created_date", "DATE", "REQUIRED"),
    ],
}


def compute_csv_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_all_tables(project: str, dataset: str, location: str = "US", dry_run: bool = False) -> dict[str, Any]:
    csv_files = sorted(CSV_DIR.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {CSV_DIR}. Run data/generate_synthetic_data.py first.")

    if dry_run:
        print(f"[LOCAL LOADER DRY RUN] Would create dataset {project}.{dataset} ({location}) and load {len(csv_files)} tables with explicit schemas:")
        for p in csv_files:
            cols = len(TABLE_SCHEMAS[p.stem])
            print(f"  - {project}.{dataset}.{p.stem} ({p.stat().st_size:,} bytes, {cols} typed cols)")
        return {"dry_run": True, "table_count": len(csv_files)}

    from google.cloud import bigquery

    client = bigquery.Client(project=project)
    dataset_ref = bigquery.Dataset(f"{project}.{dataset}")
    dataset_ref.location = location
    dataset_ref.description = "GrowthPilot AI synthetic Meridian Travel Media dataset (BigQuery Sandbox verification)."
    ds = client.create_dataset(dataset_ref, exists_ok=True)
    print(f"Ensured BigQuery dataset: {project}.{dataset} (location={ds.location})")

    report: dict[str, Any] = {
        "project": project,
        "dataset": dataset,
        "location": ds.location,
        "default_table_expiration_ms": ds.default_table_expiration_ms,
        "tables": {},
        "total_rows": 0,
    }

    for csv_path in csv_files:
        tname = csv_path.stem
        if tname not in TABLE_SCHEMAS:
            raise KeyError(f"Missing explicit schema definition for table '{tname}'.")
        bq_schema = [bigquery.SchemaField(name, ftype, mode=mode) for name, ftype, mode in TABLE_SCHEMAS[tname]]
        table_id = f"{project}.{dataset}.{tname}"
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.CSV,
            skip_leading_rows=1,
            schema=bq_schema,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            allow_quoted_newlines=True,
        )
        with open(csv_path, "rb") as f:
            load_job = client.load_table_from_file(f, table_id, job_config=job_config)
        load_job.result()
        table = client.get_table(table_id)
        report["tables"][tname] = {
            "rows": table.num_rows,
            "bytes": table.num_bytes,
            "load_job_id": load_job.job_id,
            "expires": table.expires.isoformat() if table.expires else None,
            "csv_sha256": compute_csv_sha256(csv_path),
            "column_count": len(table.schema),
        }
        report["total_rows"] += table.num_rows
        print(f"  loaded {tname}: {table.num_rows} rows, {table.num_bytes} bytes, expires={table.expires}, job_id={load_job.job_id}")

    print(f"Total BigQuery rows loaded across {len(report['tables'])} tables: {report['total_rows']}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="GCP Project ID")
    parser.add_argument("--dataset", default="growthpilot_meridian", help="BigQuery dataset name")
    parser.add_argument("--location", default="US", help="BigQuery dataset location")
    parser.add_argument("--dry-run", action="store_true", help="Print local load plan without calling GCP")
    args = parser.parse_args()
    load_all_tables(args.project, args.dataset, args.location, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
