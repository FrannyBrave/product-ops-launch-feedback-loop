"""Allowlisted commercial SQL execution engine (DuckDB default + optional live BigQuery).

Never accepts arbitrary user SQL; executes only versioned queries from sql/bigquery/*.sql
and explicitly labels execution provenance so local DuckDB execution is never misrepresented
as live Google BigQuery execution.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import duckdb

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SQL_DIR = ROOT_DIR / "sql" / "bigquery"
DUCKDB_PATH = ROOT_DIR / "data" / "meridian" / "meridian.duckdb"
MANIFEST_PATH = ROOT_DIR / "data" / "bigquery_snapshots" / "verification_manifest.json"

QUERY_CATALOG: dict[str, dict[str, str]] = {
    "01_qualified_pipeline_coverage": {
        "title": "Qualified Pipeline Coverage & Attainment by Vertical",
        "domain": "Commercial Command",
        "description": "Realized media revenue vs. annual targets, qualified open pipeline, Q4 coverage ratio, and blended ROAS.",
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
        "title": "Monthly Revenue Realization & Weighted Pipeline Forecast",
        "domain": "Commercial Command",
        "description": "Monthly realized spend combined with probability-weighted open pipeline against monthly revenue targets.",
    },
    "10_product_feedback_revenue_impact": {
        "title": "Product Roadmap RICE & Distinct-Account Revenue Exposure",
        "domain": "Product Intelligence",
        "description": "Joins product opportunities and feedback themes to distinct-account open pipeline and trailing spend.",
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
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"status": "pending_stage4_live_verification", "queries": {}}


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
        result = []
        for qid, meta in QUERY_CATALOG.items():
            sql_path = SQL_DIR / f"{qid}.sql"
            bq_meta = manifest.get("queries", {}).get(qid)
            result.append({
                "query_id": qid,
                **meta,
                "sql_path": f"sql/bigquery/{qid}.sql",
                "bigquery_sql": sql_path.read_text(encoding="utf-8") if sql_path.exists() else "",
                "bigquery_verified": bool(bq_meta and bq_meta.get("state") == "DONE" and bq_meta.get("duckdb_parity", {}).get("parity_match") is True),
                "bigquery_state": bq_meta.get("state") if bq_meta else "UNVERIFIED",
                "bigquery_job_id": bq_meta.get("job_id") if bq_meta else None,
            })
        return result

    def execute_allowlisted(self, query_id: str) -> dict[str, Any]:
        if query_id not in QUERY_CATALOG:
            raise ValueError(f"Query '{query_id}' is not in the allowlisted analytical catalog.")
        sql_path = SQL_DIR / f"{query_id}.sql"
        bq_sql = sql_path.read_text(encoding="utf-8")
        manifest = load_verification_manifest()
        bq_meta = manifest.get("queries", {}).get(query_id)

        if self.backend == "bigquery":
            rows = self._run_live_bigquery(bq_sql)
            engine_label = "Live Google BigQuery"
            is_emulated = False
        else:
            rows = self._run_duckdb(translate_bigquery_to_duckdb(bq_sql))
            if bq_meta and bq_meta.get("state") == "DONE" and bq_meta.get("duckdb_parity", {}).get("parity_match") is True:
                engine_label = f"DuckDB Local SQL (Parity Verified vs. BigQuery Sandbox — Job {bq_meta['job_id'][:8]}…)"
            elif bq_meta and bq_meta.get("state") == "BLOCKED_BY_50MB_CAP":
                engine_label = f"DuckDB Local SQL (BigQuery Dry-Run Validated; Live Halted by 50MB Per-Query Cap)"
            else:
                engine_label = "DuckDB Local SQL (Canonical BigQuery Standard SQL — Unverified in Cloud)"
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
            maximum_bytes_billed=50_000_000,
            use_query_cache=True,
        )
        result = client.query(sql, job_config=job_config).result()
        return [
            {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row.items()).items()}
            for row in result
        ]
