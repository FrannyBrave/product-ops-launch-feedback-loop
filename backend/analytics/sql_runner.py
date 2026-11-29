"""Allowlisted commercial SQL execution engine (DuckDB default + optional live BigQuery).

Never accepts arbitrary user SQL; executes only versioned queries from sql/bigquery/*.sql
and explicitly labels execution provenance so local DuckDB execution is never misrepresented
as live Google BigQuery execution.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import duckdb

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SQL_DIR = ROOT_DIR / "sql" / "bigquery"
DUCKDB_PATH = ROOT_DIR / "data" / "meridian" / "meridian.duckdb"
MANIFEST_PATH = ROOT_DIR / "data" / "bigquery_snapshots" / "verification_manifest.json"
CSV_DIR = ROOT_DIR / "data" / "meridian" / "csv"
SQL_CHANGE_REGISTER_PATH = ROOT_DIR / "data" / "sql_change_register.json"
REVALIDATION_MANIFEST_PATH = ROOT_DIR / "data" / "bigquery_revalidation" / "stage6" / "revalidation_manifest.json"

QUERY_CATALOG: dict[str, dict[str, str]] = {
    "01_qualified_pipeline_coverage": {
        "title": "Qualified Pipeline Coverage & Attainment by Vertical",
        "domain": "Commercial Command",
        "description": "Delivered media spend vs. annual targets, qualified open pipeline, Q4-closing pipeline coverage (vs. full Q4 target and vs. remaining Q4 gap), and blended ROAS.",
    },
    "02_funnel_stage_conversion": {
        "title": "Sales Funnel Stage Conversion & Dwell Time",
        "domain": "Sales Pipeline",
        "description": "Stage-by-stage opportunity progression, step conversion, cumulative conversion, and average dwell days.",
    },
    "03_stalled_opportunities_and_velocity": {
        "title": "Stalled Opportunities (>14 Days) & Pipeline Risk",
        "domain": "Sales Pipeline",
        "description": "Open opportunities ranked by dwell days in current stage with deterministic stalled flag and weighted amount.",
    },
    "04_signed_to_live_bottlenecks": {
        "title": "Signed-to-Live Campaign Activation Bottlenecks",
        "domain": "Campaign Launch",
        "description": "Average signed-to-live days, on-time launch rate, creative/pixel blocker counts, and pre-launch budget at risk.",
    },
    "05_advertiser_spend_and_expansion": {
        "title": "Advertiser Spend Pacing, Closed-Loop ROAS & Expansion Pool",
        "domain": "Revenue Expansion",
        "description": "Realized spend vs. booked budget, closed-loop ROAS, estimated annual headroom, and expansion readiness.",
    },
    "06_account_segmentation_and_demand_gaps": {
        "title": "ICP Account Segmentation & Untapped Demand Gaps",
        "domain": "Demand Generation",
        "description": "Matches ICP accounts to trailing 3-month first-party search spikes and buying signals to find untapped targets.",
    },
    "07_campaign_performance_benchmarks": {
        "title": "Audience Segment Historical Performance Benchmarks",
        "domain": "Media Planning",
        "description": "Realized eCPM, CTR, CVR, ROAS, and recent search demand by first-party travel intent segment.",
    },
    "08_experiment_channel_outcomes": {
        "title": "Growth Experiment Outcomes & Causal Design Guardrails",
        "domain": "Experimentation",
        "description": "Channel experiment conversion rates, absolute/relative lift, and observational causal-claim lock flags.",
    },
    "09_revenue_forecast_scenarios": {
        "title": "Monthly Delivered Spend vs. Target & Weighted Open Bookings",
        "domain": "Commercial Command",
        "description": "Monthly delivered media spend vs. targets, shown separately from probability-weighted open bookings by expected close month (non-additive; includes months beyond the target period).",
    },
    "10_product_feedback_revenue_impact": {
        "title": "Product Roadmap RICE & Distinct-Account Revenue Exposure",
        "domain": "Product Intelligence",
        "description": "Joins product opportunities to distinct-account open pipeline and dataset-window (Feb–Nov 2026) delivered spend. Exposure is non-additive across opportunities.",
    },
}


def translate_bigquery_to_duckdb(sql: str) -> str:
    """Translate BigQuery Standard SQL idioms into DuckDB SQL without altering analytical logic."""
    translated = sql
    # CAST(x AS STRING) -> CAST(x AS VARCHAR)
    translated = re.sub(r"AS\s+STRING\b", "AS VARCHAR", translated, flags=re.IGNORECASE)

    # DATE_DIFF(end_expr, start_expr, DAY) -> date_diff('day', start_expr, end_expr)
    # Supports nested parentheses inside expressions cleanly via forward-advancing scan.
    pattern = re.compile(r"DATE_DIFF\s*\(", re.IGNORECASE)
    search_pos = 0
    while True:
        match = pattern.search(translated, search_pos)
        if not match:
            break
        start_idx = match.start()
        idx = match.end()
        depth = 1
        args: list[str] = []
        buf: list[str] = []
        while idx < len(translated) and depth > 0:
            ch = translated[idx]
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    args.append("".join(buf).strip())
                else:
                    buf.append(ch)
            elif ch == "," and depth == 1:
                args.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
            idx += 1
        if len(args) == 3 and not args[0].startswith("'"):
            end_expr, start_expr, unit = args
            replacement = f"date_diff('{unit.lower()}', {start_expr}, {end_expr})"
            translated = translated[:start_idx] + replacement + translated[idx:]
            search_pos = start_idx + len(replacement)
        else:
            search_pos = idx
    return translated


def load_verification_manifest() -> dict[str, Any]:
    """Historical Stage 4 BigQuery Sandbox evidence (read-only; never rewritten)."""
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"status": "pending_stage4_live_verification", "queries": {}}


def load_revalidation_manifest() -> dict[str, Any]:
    """Stage 6 BigQuery re-verification evidence for corrected queries (separate from Stage 4 evidence)."""
    if REVALIDATION_MANIFEST_PATH.exists():
        return json.loads(REVALIDATION_MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"queries": {}}


def load_sql_change_register() -> dict[str, Any]:
    if SQL_CHANGE_REGISTER_PATH.exists():
        return json.loads(SQL_CHANGE_REGISTER_PATH.read_text(encoding="utf-8"))
    return {"changes": {}}


def sql_sha256(query_id: str) -> str:
    return hashlib.sha256((SQL_DIR / f"{query_id}.sql").read_text(encoding="utf-8").encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def current_input_dataset_sha256() -> str:
    """Same construction as scripts/run_bigquery_queries.py::_input_dataset_hash (CSV files are read-only at runtime)."""
    digests = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(CSV_DIR.glob("*.csv"))}
    return hashlib.sha256(json.dumps(digests, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _evidence_ok(meta: dict[str, Any] | None, evidence_input_sha: str | None, current_sql_sha: str, current_data_sha: str) -> bool:
    return bool(
        meta
        and meta.get("state") == "DONE"
        and meta.get("duckdb_parity", {}).get("parity_match") is True
        and meta.get("sql_sha256") == current_sql_sha
        and evidence_input_sha == current_data_sha
    )


def verification_status(
    query_id: str,
    manifest: dict[str, Any] | None = None,
    revalidation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Runtime check: a query is verified only if some BigQuery evidence matches the CURRENT SQL text and input data.

    Evidence sources, checked in order: Stage 4 historical manifest, then the Stage 6 revalidation manifest.
    Modified SQL matches neither, so it can never inherit a stale badge.
    """
    manifest = manifest if manifest is not None else load_verification_manifest()
    revalidation = revalidation if revalidation is not None else load_revalidation_manifest()
    hist_meta = manifest.get("queries", {}).get(query_id)
    reval_meta = revalidation.get("queries", {}).get(query_id)
    current_sql_sha = sql_sha256(query_id)
    current_data_sha = current_input_dataset_sha256()

    hist_ok = _evidence_ok(hist_meta, manifest.get("input_dataset_sha256"), current_sql_sha, current_data_sha)
    reval_ok = _evidence_ok(reval_meta, revalidation.get("input_dataset_sha256"), current_sql_sha, current_data_sha)
    known_data = {manifest.get("input_dataset_sha256"), revalidation.get("input_dataset_sha256")}
    if hist_ok:
        status, source, current = "verified_current", "stage4_historical", hist_meta
    elif reval_ok:
        status, source, current = "verified_current", "stage6_revalidation", reval_meta
    elif not hist_meta and not reval_meta:
        status, source, current = "unverified", None, None
    elif current_data_sha not in known_data:
        status, source, current = "pending_revalidation_data_changed", None, None
    else:
        status, source, current = "pending_revalidation_sql_changed", None, None
    verified_at = None
    if source == "stage4_historical":
        verified_at = manifest.get("verified_at")
    elif source == "stage6_revalidation":
        verified_at = revalidation.get("verified_at")
    return {
        "status": status,
        "evidence_source": source,
        "current_sql_sha256": current_sql_sha,
        "verified_job_id": current.get("job_id") if current else None,
        "verified_at": verified_at,
        "historical_sql_sha256": hist_meta.get("sql_sha256") if hist_meta else None,
        "sql_hash_matches_historical": bool(hist_meta) and hist_meta.get("sql_sha256") == current_sql_sha,
        "input_data_hash_matches_historical": manifest.get("input_dataset_sha256") == current_data_sha,
        "historical_job_id": hist_meta.get("job_id") if hist_meta else None,
        "historical_state": hist_meta.get("state") if hist_meta else None,
        "revalidation_job_id": reval_meta.get("job_id") if reval_meta else None,
    }


def _engine_badge(vstatus: dict[str, Any]) -> str:
    job = (vstatus.get("historical_job_id") or "")[:8]
    status = vstatus["status"]
    if status == "verified_current" and vstatus.get("evidence_source") == "stage6_revalidation":
        return (
            "DuckDB Local SQL (Corrected Query — Matches Stage 6 BigQuery Sandbox Re-verification, Job "
            f"{(vstatus.get('verified_job_id') or '')[:8]}…; SQL & data hashes re-checked)"
        )
    if status == "verified_current":
        return f"DuckDB Local SQL (Matches Historical BigQuery Sandbox Result — Job {job}…; SQL & data hashes re-checked)"
    if status == "pending_revalidation_sql_changed":
        return (
            "DuckDB Local SQL (Corrected Query — Pending Renewed BigQuery Verification; "
            f"historical Job {job}… verified a superseded SQL version)"
        )
    if status == "pending_revalidation_data_changed":
        return "DuckDB Local SQL (Input Data Changed — Pending Renewed BigQuery Verification)"
    return "DuckDB Local SQL (Canonical BigQuery Standard SQL — Unverified in Cloud)"


class AnalyticsRunner:
    def __init__(self, db_path: Path | None = None, backend: str | None = None):
        self.db_path = db_path or DUCKDB_PATH
        public_lock = os.environ.get("PUBLIC_DEMO_LOCK", "true").lower() != "false"
        req_backend = (backend or os.environ.get("ANALYTICS_BACKEND", "duckdb")).lower()
        # Public demo lock prevents activating live BigQuery queries from public deployment.
        if public_lock or req_backend != "bigquery":
            self.backend = "duckdb"
        else:
            self.backend = "bigquery"

    def list_queries(self) -> list[dict[str, Any]]:
        manifest = load_verification_manifest()
        register = load_sql_change_register().get("changes", {})
        result = []
        for qid, meta in QUERY_CATALOG.items():
            sql_path = SQL_DIR / f"{qid}.sql"
            vstatus = verification_status(qid, manifest)
            result.append({
                "query_id": qid,
                **meta,
                "sql_path": f"sql/bigquery/{qid}.sql",
                "bigquery_sql": sql_path.read_text(encoding="utf-8") if sql_path.exists() else "",
                "bigquery_verified": vstatus["status"] == "verified_current",
                "verification_status": vstatus["status"],
                "verification": vstatus,
                "sql_change_record": register.get(qid),
                "bigquery_state": vstatus["historical_state"] or "UNVERIFIED",
                "bigquery_job_id": vstatus["verified_job_id"] or vstatus["historical_job_id"],
                "verification_evidence_source": vstatus["evidence_source"],
                "engine_badge": _engine_badge(vstatus),
            })
        return result

    def execute_allowlisted(self, query_id: str) -> dict[str, Any]:
        if query_id not in QUERY_CATALOG:
            raise ValueError(f"Query '{query_id}' is not in the allowlisted analytical catalog.")
        sql_path = SQL_DIR / f"{query_id}.sql"
        bq_sql = sql_path.read_text(encoding="utf-8")
        manifest = load_verification_manifest()
        bq_meta = manifest.get("queries", {}).get(query_id)
        vstatus = verification_status(query_id, manifest)

        if self.backend == "bigquery":
            rows = self._run_live_bigquery(bq_sql)
            engine_label = "Live Google BigQuery"
            is_emulated = False
        else:
            rows = self._run_duckdb(translate_bigquery_to_duckdb(bq_sql))
            engine_label = _engine_badge(vstatus)
            is_emulated = True

        return {
            "query_id": query_id,
            "title": QUERY_CATALOG[query_id]["title"],
            "domain": QUERY_CATALOG[query_id]["domain"],
            "description": QUERY_CATALOG[query_id]["description"],
            "execution_engine": self.backend,
            "engine_badge": engine_label,
            "is_local_emulation": is_emulated,
            "bigquery_sql": bq_sql,
            "bigquery_verification": bq_meta,
            "verification_status": vstatus["status"],
            "verification": vstatus,
            "row_count": len(rows),
            "rows": rows,
        }

    def query_duckdb_raw(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        """Internal trusted server-side query helper against local DuckDB."""
        return self._run_duckdb(sql, params)

    def _run_duckdb(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        if not self.db_path.exists():
            from data.generate_synthetic_data import build_duckdb
            build_duckdb()
        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            rel = con.execute(sql, params or [])
            cols = [desc[0] for desc in rel.description]
            raw_rows = rel.fetchall()
            out = []
            for r in raw_rows:
                row_dict = {}
                for col, val in zip(cols, r):
                    if hasattr(val, "isoformat"):
                        row_dict[col] = val.isoformat()
                    else:
                        row_dict[col] = val
                out.append(row_dict)
            return out
        finally:
            con.close()

    def _run_live_bigquery(self, sql: str) -> list[dict[str, Any]]:
        from google.cloud import bigquery

        project = os.environ.get("BIGQUERY_PROJECT")
        dataset = os.environ.get("BIGQUERY_DATASET", "growthpilot_meridian")
        if not project:
            raise RuntimeError("BIGQUERY_PROJECT must be set when ANALYTICS_BACKEND=bigquery.")
        client = bigquery.Client(project=project)
        job_config = bigquery.QueryJobConfig(
            default_dataset=f"{project}.{dataset}",
            maximum_bytes_billed=int(os.environ.get("BIGQUERY_MAX_BYTES_BILLED", "70000000")),
            use_query_cache=True,
        )
        result = client.query(sql, job_config=job_config).result()
        return [
            {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row.items()).items()}
            for row in result
        ]
