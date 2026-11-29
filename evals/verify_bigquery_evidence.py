"""Offline consistency check of ALL BigQuery verification evidence (zero cloud requests).

Checks the Stage 4 historical manifest and the Stage 6 revalidation manifest together:
- every snapshot file exists and its rows re-hash to the recorded result_sha256;
- recorded SQL hashes match the current SQL for the evidence each query relies on;
- both manifests were produced from the current input CSVs;
- authorized byte limits hold (per query, Stage 6 additional, lifetime <= 500 MB);
- every one of the 10 canonical queries is currently verified by exactly one evidence source.

Usage:
    python -m evals.verify_bigquery_evidence
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from backend.analytics.sql_runner import (
    QUERY_CATALOG,
    current_input_dataset_sha256,
    load_revalidation_manifest,
    load_sql_change_register,
    load_verification_manifest,
    sql_sha256,
    verification_status,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
HIST_DIR = ROOT_DIR / "data" / "bigquery_snapshots"
REVAL_DIR = ROOT_DIR / "data" / "bigquery_revalidation" / "stage6"
PER_QUERY_CAP = 70_000_000
STAGE6_ADDITIONAL_CAP = 100_000_000
LIFETIME_CAP = 500_000_000


def _canon(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def verify_bigquery_evidence() -> dict[str, Any]:
    errors: list[str] = []
    hist = load_verification_manifest()
    reval = load_revalidation_manifest()
    register = load_sql_change_register().get("changes", {})
    data_sha = current_input_dataset_sha256()

    for label, manifest, folder in (("stage4", hist, HIST_DIR), ("stage6", reval, REVAL_DIR)):
        if manifest.get("input_dataset_sha256") != data_sha:
            errors.append(f"{label}: input dataset hash differs from current CSVs")
        for qid, meta in manifest.get("queries", {}).items():
            snap = folder / f"{qid}.json"
            if not snap.exists():
                errors.append(f"{label}: missing snapshot {snap.name}")
                continue
            if _canon(json.loads(snap.read_text(encoding="utf-8"))) != meta.get("result_sha256"):
                errors.append(f"{label}: {qid} snapshot does not match recorded result_sha256")
            if int(meta.get("bytes_billed") or 0) > PER_QUERY_CAP:
                errors.append(f"{label}: {qid} billed above the per-query cap")

    hist_billed = int(hist.get("aggregate_bytes_billed", 0))
    stage6_billed = sum(int(q.get("bytes_billed") or 0) for q in reval.get("queries", {}).values())
    lifetime = hist_billed + stage6_billed
    if stage6_billed != int(reval.get("aggregate_bytes_billed", stage6_billed)):
        errors.append("stage6: aggregate_bytes_billed does not equal the sum of query bytes")
    if reval and int(reval.get("lifetime_bytes_billed_after", lifetime)) != lifetime:
        errors.append("stage6: recorded lifetime bytes inconsistent with Stage 4 + Stage 6 totals")
    if stage6_billed > STAGE6_ADDITIONAL_CAP:
        errors.append("stage6: additional metered bytes exceed 100 MB authorization")
    if lifetime > LIFETIME_CAP:
        errors.append("lifetime metered bytes exceed 500 MB authorization")

    for qid, rec in register.items():
        rq = reval.get("queries", {}).get(qid)
        if not rq:
            errors.append(f"{qid}: corrected query has no Stage 6 revalidation evidence")
            continue
        if rq.get("sql_sha256") != rec["corrected_sql_sha256"] or rq.get("superseded_sql_sha256") != rec["superseded_sql_sha256"]:
            errors.append(f"{qid}: revalidation SQL hashes disagree with the change register")
        if hist["queries"][qid]["sql_sha256"] != rec["superseded_sql_sha256"]:
            errors.append(f"{qid}: historical evidence no longer refers to the superseded SQL")

    status = {}
    for qid in QUERY_CATALOG:
        vs = verification_status(qid, hist, reval)
        status[qid] = {"status": vs["status"], "evidence_source": vs["evidence_source"], "job_id": vs["verified_job_id"]}
        if vs["status"] != "verified_current":
            errors.append(f"{qid}: not currently verified ({vs['status']})")
        expected_source = "stage6_revalidation" if qid in register else "stage4_historical"
        if vs["evidence_source"] != expected_source:
            errors.append(f"{qid}: unexpected evidence source {vs['evidence_source']}")
        if vs["current_sql_sha256"] != sql_sha256(qid):
            errors.append(f"{qid}: SQL hash inconsistency")

    return {
        "consistent": not errors,
        "errors": errors,
        "stage4_historical_bytes_billed": hist_billed,
        "stage6_additional_bytes_billed": stage6_billed,
        "lifetime_bytes_billed": lifetime,
        "current_status": status,
    }


if __name__ == "__main__":
    res = verify_bigquery_evidence()
    print(json.dumps(res, indent=2))
    if not res["consistent"]:
        raise SystemExit(1)
