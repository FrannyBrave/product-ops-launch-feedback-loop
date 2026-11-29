"""Zero-cost offline evidence & benchmark reproducibility verifier.

Reconstructs and cross-checks all headline Stage 4 metrics directly from frozen
repository artifacts WITHOUT making any Claude API or Google BigQuery requests.

Checks verified:
1. Frozen benchmark dataset SHA-256 & config integrity (evals/frozen_stage4_config.json).
2. Dev Run 1 -> Dev Run 2 -> Frozen Held-Out report consistency & exact denominators.
3. Cumulative usage ledger token-to-USD arithmetic reconciliation ($0.432458 / 40 attempts).
4. BigQuery Sandbox verification manifest (10/10 parity, 367,001,600 B < 500 MB cap, 10 snapshots).
5. Recorded public demo Claude traces input_sha256 compatibility & zero warnings.
6. Independent pure-Python commercial analytics cross-checks.
7. Byte-level integrity of all preserved Stage 4 artifacts, current-vs-historical BigQuery status,
   and reproducibility of the Stage 6 post-hoc assessment.

Usage:
    python -m evals.reproduce_evidence
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

from backend.ai.service import AIService, estimate_cost_usd
from backend.analytics.sql_runner import AnalyticsRunner
from backend.engines.icp_scorer import ICPWeights, score_account_icp
from backend.analytics.sql_runner import load_sql_change_register, verification_status
from evals.posthoc_stage6_assessment import build_assessment as build_posthoc
from evals.verify_commercial_math import verify_all as verify_commercial_math
from evals.verify_frozen_artifacts import verify_frozen_artifacts

ROOT_DIR = Path(__file__).resolve().parent.parent


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reproduce_all() -> dict[str, Any]:
    errors: list[str] = []

    # 1. Frozen benchmark integrity
    frozen_cfg = json.loads((ROOT_DIR / "evals/frozen_stage4_config.json").read_text(encoding="utf-8"))
    heldout_path = ROOT_DIR / frozen_cfg["heldout_dataset_path"]
    actual_ho_sha = _sha256_file(heldout_path)
    frozen_sha_ok = actual_ho_sha == frozen_cfg["heldout_dataset_sha256"]
    if not frozen_sha_ok:
        errors.append("Frozen held-out dataset SHA-256 mismatch!")

    # 2. Eval reports consistency (Dev 1, Dev 2, Final Held-Out)
    dev1 = json.loads((ROOT_DIR / "evals/reports/stage4_dev_run1.json").read_text(encoding="utf-8"))
    dev2 = json.loads((ROOT_DIR / "evals/reports/stage4_dev_run2.json").read_text(encoding="utf-8"))
    ho_final = json.loads((ROOT_DIR / "evals/reports/stage4_heldout_final.json").read_text(encoding="utf-8"))
    if ho_final["frozen_config"]["heldout_dataset_sha256"] != actual_ho_sha:
        errors.append("Held-out report dataset SHA-256 does not match current file!")

    wf = ho_final["workflows"]
    a_details = wf["A_account_qualification_and_research"]["details"]
    n_acc = len(a_details)

    def _frac(count: int, n: int) -> str:
        return f"{count}/{n}"

    def _from_rate(rate: float, n: int) -> str:
        # Denominator comes from the saved case count, never an assumed constant.
        return _frac(int(round(rate * n)), n)

    n_fb = wf["C1_product_feedback_triage"]["items_evaluated"]
    heldout_summary = {
        "account_qualification": {
            "ai_tier_matches_reference_label": _frac(sum(1 for d in a_details if d["tier_match"]), n_acc),
            "ai_tier_agrees_with_supplied_deterministic_tier": _frac(sum(1 for d in a_details if d["ai_tier"] == d["deterministic_tier"]), n_acc),
            "deterministic_tier_matches_reference_label": _frac(sum(1 for d in a_details if d["deterministic_tier"] == d["expected_tier"]), n_acc),
            "tier_macro_f1": wf["A_account_qualification_and_research"]["tier_macro_f1"],
            "sparse_evidence": _frac(wf["A_account_qualification_and_research"]["sparse_evidence_correct"], wf["A_account_qualification_and_research"]["sparse_evidence_cases"]),
            "unsupported_signal_citation_ids": wf["A_account_qualification_and_research"]["unsupported_signal_citations"],
        },
        "outreach_drafting": {
            "company_personalization": _from_rate(wf["B_outreach_drafting"]["personalized_company_rate"], wf["B_outreach_drafting"]["cases_evaluated"]),
            "contact_personalization": _from_rate(wf["B_outreach_drafting"]["personalized_contact_rate"], wf["B_outreach_drafting"]["cases_evaluated"]),
            "draft_approval_compliance": _from_rate(wf["B_outreach_drafting"]["human_approval_draft_compliance"], wf["B_outreach_drafting"]["cases_evaluated"]),
        },
        "product_feedback_triage": {
            "product_area_classification": _from_rate(wf["C1_product_feedback_triage"]["product_area_accuracy"], n_fb),
            "feedback_type": _from_rate(wf["C1_product_feedback_triage"]["feedback_type_accuracy"], n_fb),
            "escalation": _from_rate(wf["C1_product_feedback_triage"]["escalation_accuracy"], n_fb),
            "clarification": _from_rate(wf["C1_product_feedback_triage"]["clarification_accuracy"], n_fb),
            "duplicate_account_theme_dedup": wf["C1_product_feedback_triage"]["duplicate_account_theme_dedup_passed"],
            "note": "Routing is a deterministic lookup from product area and is not counted separately. See evals/reviews/stage6_posthoc_assessment.json for class distributions.",
        },
        "release_briefing": {
            "passed": wf["C2_release_briefing"]["passed"],
            "internal_only_leaked": wf["C2_release_briefing"]["internal_only_leaked"],
            "missing_info_flagged": wf["C2_release_briefing"]["missing_info_flagged"],
            "validation_warnings": len(wf["C2_release_briefing"]["validation_warnings"]),
        },
        "commercial_recommendations": {
            "historical_keyword_checks_passed": f"{wf['D_commercial_recommendations']['cases_passed']}/{wf['D_commercial_recommendations']['cases_evaluated']}",
        },
    }

    # 3. Recompute usage ledger token-cost arithmetic
    ledger = json.loads((ROOT_DIR / "evals/reports/usage_ledger.json").read_text(encoding="utf-8"))
    recomputed_cost = sum(estimate_cost_usd(c["model"], c["input_tokens"], c["output_tokens"]) for c in ledger["calls"])
    recomputed_in = sum(c["input_tokens"] for c in ledger["calls"])
    recomputed_out = sum(c["output_tokens"] for c in ledger["calls"])
    ledger_consistent = (
        len(ledger["calls"]) == ledger["total_attempts"]
        and recomputed_in == ledger["total_input_tokens"]
        and recomputed_out == ledger["total_output_tokens"]
        and math.isclose(recomputed_cost, ledger["total_estimated_cost_usd"], abs_tol=1e-4)
        and ledger["total_estimated_cost_usd"] <= 5.0
        and ledger["total_attempts"] <= 200
    )
    if not ledger_consistent:
        errors.append("Usage ledger arithmetic or cap check failed!")

    # 4. BigQuery manifest & 10 snapshots
    manifest = json.loads((ROOT_DIR / "data/bigquery_snapshots/verification_manifest.json").read_text(encoding="utf-8"))
    csv_digests = {p.name: _sha256_file(p) for p in sorted((ROOT_DIR / "data/meridian/csv").glob("*.csv"))}
    actual_csv_sha = hashlib.sha256(json.dumps(csv_digests, sort_keys=True).encode("utf-8")).hexdigest()
    bq_ok = (
        manifest["all_queries_parity_passed"] is True
        and len(manifest["queries"]) == 10
        and manifest["sandbox_mode_evidence"]["tables_loaded"] == 17
        and manifest["sandbox_mode_evidence"]["total_rows_loaded"] == 2282
        and manifest["aggregate_bytes_billed"] <= manifest["max_aggregate_bytes_guard"]
        and manifest["input_dataset_sha256"] == actual_csv_sha
        and all((ROOT_DIR / "data/bigquery_snapshots" / f"{qid}.json").exists() for qid in manifest["queries"])
    )
    if not bq_ok:
        errors.append("BigQuery manifest / snapshot / CSV SHA verification failed!")
    current_status = {qid: verification_status(qid, manifest)["status"] for qid in manifest["queries"]}
    register = load_sql_change_register().get("changes", {})
    for qid, status in current_status.items():
        if status != "verified_current" and qid not in register:
            errors.append(f"{qid} lost BigQuery verification without a recorded SQL change.")
        if qid in register and register[qid]["corrected_sql_sha256"] != verification_status(qid, manifest)["current_sql_sha256"]:
            errors.append(f"{qid} SQL differs from its recorded corrected hash in data/sql_change_register.json.")

    # 4b. Frozen artifact integrity (byte-level)
    frozen_res = verify_frozen_artifacts()
    if not frozen_res["all_frozen_artifacts_intact"]:
        errors.append(f"Frozen artifacts changed: {frozen_res['mismatched'] + frozen_res['missing']}")

    # 4c. Post-hoc Stage 6 assessment is reproducible from frozen inputs
    posthoc_path = ROOT_DIR / "evals/reviews/stage6_posthoc_assessment.json"
    posthoc_ok = posthoc_path.exists() and json.loads(posthoc_path.read_text(encoding="utf-8")) == build_posthoc()
    if not posthoc_ok:
        errors.append("Stage 6 post-hoc assessment file does not match a fresh recomputation.")

    # 5. Recorded Claude traces SHA compatibility in replay mode
    ai = AIService(mode="replay")
    runner = AnalyticsRunner(backend="duckdb")
    trace_checks = {}
    for aid in ["ACC-001", "ACC-002", "ACC-043"]:
        acc = runner.query_duckdb_raw("SELECT * FROM advertiser_accounts WHERE account_id = ?", [aid])[0]
        contacts = runner.query_duckdb_raw("SELECT * FROM account_contacts WHERE account_id = ?", [aid])
        sigs = runner.query_duckdb_raw("SELECT * FROM buying_signals WHERE account_id = ? ORDER BY strength_score DESC", [aid])
        seg = runner.query_duckdb_raw("SELECT * FROM audience_segments WHERE segment_id = ?", [acc["primary_segment_id"]])[0]
        yoy = float(
            runner.query_duckdb_raw(
                "SELECT AVG(yoy_search_growth) AS g FROM search_booking_demand WHERE segment_id = ? AND CAST(month_start AS DATE) >= DATE '2026-09-01'",
                [acc["primary_segment_id"]],
            )[0]["g"] or 0.0
        )
        icp = score_account_icp(acc, sigs, yoy, ICPWeights())
        brief = ai.generate_account_brief_and_outreach(acc, contacts, sigs, icp, seg)
        ok = brief["provenance"]["mode"] == "recorded_claude_trace" and brief["provenance"]["trace_verified_sha"] is True and not brief["validation_warnings"]
        trace_checks[aid] = ok
        if not ok:
            errors.append(f"Recorded trace check failed for {aid}")

    rel = json.loads((ROOT_DIR / "data/meridian/shipped_releases.json").read_text(encoding="utf-8"))[0]
    rel_brief = ai.get_release_briefing(rel)
    rel_ok = rel_brief["provenance"]["mode"] == "recorded_claude_trace" and rel_brief["provenance"]["trace_verified_sha"] is True and not rel_brief["validation_warnings"]
    trace_checks["REL-2026-11"] = rel_ok
    if not rel_ok:
        errors.append("Recorded trace check failed for REL-2026-11")

    # 6. Independent commercial math
    math_res = verify_commercial_math()
    if not math_res["all_independent_checks_passed"]:
        errors.append("Independent commercial math verification failed!")

    return {
        "reproduction_passed": len(errors) == 0,
        "errors": errors,
        "frozen_heldout_sha256_verified": frozen_sha_ok,
        "dev_refinement_delta": {
            "feedback_area_accuracy": f"{dev1['product_feedback_triage']['area_routing_accuracy']} -> {dev2['product_feedback_triage']['area_routing_accuracy']}",
            "feedback_clarification_accuracy": f"{dev1['product_feedback_triage']['clarification_accuracy']} -> {dev2['product_feedback_triage']['clarification_accuracy']}",
            "outreach_all_guardrails": f"{dev1['account_qualification_and_outreach']['outreach_all_guardrails_pass_rate']} -> {dev2['account_qualification_and_outreach']['outreach_all_guardrails_pass_rate']}",
        },
        "heldout_v2_summary": heldout_summary,
        "usage_ledger_reconciled": {
            "consistent": ledger_consistent,
            "total_attempts": ledger["total_attempts"],
            "total_input_tokens": recomputed_in,
            "total_output_tokens": recomputed_out,
            "recomputed_estimated_cost_usd": round(recomputed_cost, 6),
        },
        "frozen_artifacts": frozen_res,
        "posthoc_assessment_reproducible": posthoc_ok,
        "bigquery_current_verification_status": current_status,
        "bigquery_manifest_verified": {
            "historical_10_of_10_parity_evidence_intact": bq_ok,
            "tables_loaded": manifest["sandbox_mode_evidence"]["tables_loaded"],
            "total_rows": manifest["sandbox_mode_evidence"]["total_rows_loaded"],
            "aggregate_bytes_processed": manifest["aggregate_bytes_processed"],
            "aggregate_bytes_billed": manifest["aggregate_bytes_billed"],
        },
        "recorded_traces_verified": trace_checks,
        "independent_commercial_math_passed": math_res["all_independent_checks_passed"],
    }


if __name__ == "__main__":
    out = reproduce_all()
    print(json.dumps(out, indent=2))
    if not out["reproduction_passed"]:
        raise SystemExit(1)
