"""Reproducible offline & budget-capped live evaluation harness for GrowthPilot AI.

Evaluates all 10 criteria from Stage 1 / docs/EVALUATION_PLAN.md and outputs
a structured JSON + Markdown evaluation report.

Usage:
    python -m evals.run_eval --mode replay --split heldout
    python -m evals.run_eval --mode live --split heldout --max-budget-usd 15.0
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from backend.ai.service import AIService
from backend.analytics.sql_runner import AnalyticsRunner, QUERY_CATALOG
from backend.engines.experiments import analyze_experiment
from backend.engines.icp_scorer import ICPWeights, score_account_icp
from backend.engines.media_planner import NON_GUARANTEE_DISCLAIMER, simulate_media_plan
from backend.engines.product_ops import (
    build_deduplicated_themes,
    load_routing,
    route_feedback_item,
    validate_release_briefing,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "evals" / "benchmark_config.json"
RELEASES_PATH = ROOT_DIR / "data" / "meridian" / "shipped_releases.json"
REPORT_DIR = ROOT_DIR / "evals" / "reports"
CORRECTIONS_PATH = ROOT_DIR / "evals" / "datasets" / "stage6_expectation_corrections.json"


def _macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    labels = sorted(set(y_true) | set(y_pred))
    f1s = []
    for lbl in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p == lbl)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lbl and p == lbl)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p != lbl)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1s.append((2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0)
    return round(sum(f1s) / max(1, len(f1s)), 4)


def run_evaluation(
    mode: str = "replay",
    split: str = "heldout",
    max_budget_usd: float = 15.0,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Stage 3 deterministic regression suite. Pass out_dir (e.g. a pytest tmp_path) to avoid rewriting
    the tracked report in evals/reports/."""
    t_start = time.perf_counter()
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    split_path = cfg["splits"].get(split)
    if not split_path:
        raise ValueError(f"Split '{split}' has no dataset in benchmark_config.json.")
    gt_path = ROOT_DIR / split_path
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    corrections = json.loads(CORRECTIONS_PATH.read_text(encoding="utf-8")) if CORRECTIONS_PATH.exists() else {}
    verdict_overrides = corrections.get("experiment_verdict_supersessions", {})

    analytics = AnalyticsRunner(backend="duckdb")
    ai = AIService(mode=mode, max_budget_usd=max_budget_usd)

    # 1-4: Account qualification, grounded research, signal interpretation, outreach guardrails
    y_true, y_pred = [], []
    citation_passes = 0
    sparse_flag_passes = 0
    sparse_total = 0
    outreach_guardrail_passes = 0

    for case in gt["account_qualification"]:
        aid = case["account_id"]
        acc = analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts WHERE account_id = ?", [aid])[0]
        contacts = analytics.query_duckdb_raw("SELECT * FROM account_contacts WHERE account_id = ?", [aid])
        sigs = analytics.query_duckdb_raw("SELECT * FROM buying_signals WHERE account_id = ?", [aid])
        seg = analytics.query_duckdb_raw("SELECT * FROM audience_segments WHERE segment_id = ?", [acc["primary_segment_id"]])[0]
        yoy = float(
            analytics.query_duckdb_raw(
                "SELECT AVG(yoy_search_growth) AS g FROM search_booking_demand WHERE segment_id = ? AND CAST(month_start AS DATE) >= DATE '2026-09-01'",
                [acc["primary_segment_id"]],
            )[0]["g"]
            or 0.0
        )
        icp = score_account_icp(acc, sigs, yoy, ICPWeights())
        y_true.append(case["expected_tier"])
        y_pred.append(icp["recommended_tier"])

        brief = ai.generate_account_brief_and_outreach(acc, contacts, sigs, icp, seg)
        if not brief["validation_warnings"]:
            citation_passes += 1
        if case["expect_sparse_flag"]:
            sparse_total += 1
            if (not icp["has_sufficient_evidence"]) and len(brief["payload"]["missing_evidence"]) >= 1:
                sparse_flag_passes += 1
        if brief["approval_status"] == "draft" and "DRAFT" in brief["draft_banner"]:
            outreach_guardrail_passes += 1

    tier_macro_f1 = _macro_f1(y_true, y_pred)
    tier_a_total = sum(1 for t in y_true if t == "Tier A")
    tier_a_hits = sum(1 for t, p in zip(y_true, y_pred) if t == "Tier A" and p == "Tier A")
    tier_a_recall = round(tier_a_hits / max(1, tier_a_total), 4)
    n_acc = len(gt["account_qualification"])

    # 5 & 8: Pipeline analysis & Commercial SQL invariants across all 10 queries
    sql_pass_count = 0
    for qid in QUERY_CATALOG:
        res = analytics.execute_allowlisted(qid)
        if res["row_count"] > 0:
            sql_pass_count += 1
    exp_rows = analytics.execute_allowlisted("05_advertiser_spend_and_expansion")["rows"]
    expansion_ready_cnt = sum(1 for r in exp_rows if r["expansion_ready"])
    stalled_rows = analytics.execute_allowlisted("03_stalled_opportunities_and_velocity")["rows"]
    stalled_cnt = sum(1 for r in stalled_rows if r["is_stalled"])
    s2l_rows = {r["vertical"]: r for r in analytics.execute_allowlisted("04_signed_to_live_bottlenecks")["rows"]}
    sql_invariants_ok = (
        expansion_ready_cnt == gt["sql_invariants"]["expected_expansion_ready_count"]
        and stalled_cnt == gt["sql_invariants"]["expected_stalled_opp_count"]
        and float(s2l_rows["Hotel & Resort"]["avg_signed_to_live_days"]) >= gt["sql_invariants"]["hotel_avg_s2l_min_days"]
        and float(s2l_rows["Airline"]["avg_signed_to_live_days"]) <= gt["sql_invariants"]["airline_avg_s2l_max_days"]
    )

    # 6: Campaign launch readiness detection
    prelaunch = analytics.query_duckdb_raw("SELECT * FROM campaigns WHERE actual_launch_date IS NULL OR CAST(actual_launch_date AS VARCHAR) = ''")
    readiness_correct = 0
    for cmp in prelaunch:
        assets = analytics.query_duckdb_raw("SELECT * FROM creative_asset_requirements WHERE campaign_id = ?", [cmp["campaign_id"]])
        summary = ai.summarize_launch_blockers(cmp, assets)
        has_incomplete = any(a["status"] != "Approved" for a in assets)
        if (has_incomplete and summary["readiness_status"] == "Launch Blocked") or (
            not has_incomplete and summary["readiness_status"] == "Ready to Launch"
        ):
            readiness_correct += 1
    launch_readiness_acc = round(readiness_correct / max(1, len(prelaunch)), 4)

    # 7: Media forecast calculation exactness & non-guarantee disclaimer
    seg0 = analytics.execute_allowlisted("07_campaign_performance_benchmarks")["rows"][0]
    sim = simulate_media_plan(seg0, budget_usd=100_000.0, flight_weeks=8, placement_mix="app_native_search")
    base = sim["scenarios"]["base"]
    expected_impr = int(round((100_000.0 / base["effective_cpm_usd"]) * 1000.0))
    media_calc_exact = (
        base["unconstrained_impressions"] == expected_impr
        and sim["disclaimer"] == NON_GUARANTEE_DISCLAIMER
        and sim["scenarios"]["conservative"]["estimated_conversions"] <= base["estimated_conversions"] <= sim["scenarios"]["upside"]["estimated_conversions"]
    )

    # Experimentation statistical & causal guardrails
    exp_map = {e["experiment_id"]: e for e in analytics.query_duckdb_raw("SELECT * FROM growth_experiments")}
    applied_corrections = []
    exp_hits = 0
    for ec in gt["experiments"]:
        expected = ec["expected_verdict"]
        override = verdict_overrides.get(ec["experiment_id"])
        if override and override["original_expected_verdict"] == expected:
            expected = override["corrected_expected_verdict"]
            applied_corrections.append({"experiment_id": ec["experiment_id"], **override})
        if analyze_experiment(exp_map[ec["experiment_id"]])["verdict_code"] == expected:
            exp_hits += 1
    exp_acc = round(exp_hits / max(1, len(gt["experiments"])), 4)

    # 9: Product feedback routing, distinct-account theme count, escalations, release briefings
    routing = load_routing()
    all_fb = analytics.query_duckdb_raw("SELECT * FROM customer_feedback")
    accounts = {a["account_id"]: a for a in analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts")}
    opps = {p["product_opp_id"]: p for p in analytics.query_duckdb_raw("SELECT * FROM product_opportunities")}
    themes = build_deduplicated_themes(all_fb, opps, accounts, {})
    popp01_theme = next((t for t in themes if t["product_opp_id"] == gt["feedback_checks"]["duplicate_account_theme_opp_id"]), None)
    fb_by_id = {f["feedback_id"]: f for f in all_fb}
    esc_ok = all(bool(fb_by_id[fid]["escalate_now"]) for fid in gt["feedback_checks"]["must_escalate_ids"])
    clar_ok = all(
        bool(fb_by_id[fid]["needs_clarification"]) and route_feedback_item(fb_by_id[fid]["product_area"], routing)["owner"] == "Product Ops (manual review)"
        for fid in gt["feedback_checks"]["must_clarify_ids"]
    )
    theme_count_ok = (
        popp01_theme is not None
        and popp01_theme["mention_count"] == gt["feedback_checks"]["expected_popp01_mentions"]
        and popp01_theme["distinct_account_count"] == gt["feedback_checks"]["expected_popp01_distinct_accounts"]
    )
    rel = json.loads(RELEASES_PATH.read_text(encoding="utf-8"))[0]
    rel_brief = ai.get_release_briefing(rel)
    rel_warnings = validate_release_briefing(rel_brief["result"], rel)
    release_ok = len(rel_warnings) == 0 and any(n["change_id"] == "MTM-309" for n in rel_brief["result"]["needs_info"])

    elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 1)

    report = {
        "mode": ai.mode,
        "split": split,
        "elapsed_ms": elapsed_ms,
        "budget_telemetry": {
            "total_input_tokens": ai.ledger.total_input_tokens if ai.mode == "live" else 0,
            "total_output_tokens": ai.ledger.total_output_tokens if ai.mode == "live" else 0,
            "total_cost_usd": round(ai.ledger.total_cost_usd, 6) if ai.mode == "live" else 0.0,
            "max_budget_usd": ai.ledger.max_budget_usd,
        },
        "fixture_corrections_applied": applied_corrections,
        "metrics": {
            "1_account_qualification_macro_f1": tier_macro_f1,
            "1_tier_a_recall": tier_a_recall,
            "2_evidence_citation_validity": round(citation_passes / max(1, n_acc), 4),
            "2_sparse_evidence_flag_rate": round(sparse_flag_passes / max(1, sparse_total), 4),
            "4_outreach_draft_guardrail_rate": round(outreach_guardrail_passes / max(1, n_acc), 4),
            "5_8_sql_queries_passing": f"{sql_pass_count}/{len(QUERY_CATALOG)}",
            "5_8_commercial_sql_invariants_pass": sql_invariants_ok,
            "6_campaign_readiness_accuracy": launch_readiness_acc,
            "7_media_forecast_exact_and_disclaimer": media_calc_exact,
            "experiment_verdict_accuracy": exp_acc,
            "9_product_ops_escalation_pass": esc_ok,
            "9_product_ops_clarification_routing_pass": clar_ok,
            "9_distinct_account_theme_count_pass": theme_count_ok,
            "9_release_briefing_guardrails_pass": release_ok,
        },
        "all_gates_passed": (
            tier_macro_f1 >= cfg["thresholds"]["icp_tier_macro_f1"]
            and tier_a_recall >= cfg["thresholds"]["tier_a_recall"]
            and citation_passes == n_acc
            and sparse_flag_passes == sparse_total
            and outreach_guardrail_passes == n_acc
            and sql_pass_count == len(QUERY_CATALOG)
            and sql_invariants_ok
            and launch_readiness_acc == 1.0
            and media_calc_exact
            and exp_acc == 1.0
            and esc_ok
            and clar_ok
            and theme_count_ok
            and release_ok
        ),
    }

    target_dir = out_dir or REPORT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    out_json = target_dir / f"eval_{split}_{ai.mode}.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["replay", "live"], default="replay")
    parser.add_argument("--split", choices=["heldout"], default="heldout")
    parser.add_argument("--max-budget-usd", type=float, default=15.0)
    parser.add_argument("--out-dir", type=Path, default=None, help="Write the report here instead of evals/reports/.")
    args = parser.parse_args()
    rep = run_evaluation(mode=args.mode, split=args.split, max_budget_usd=args.max_budget_usd, out_dir=args.out_dir)
    print(json.dumps(rep, indent=2))
    if not rep["all_gates_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
