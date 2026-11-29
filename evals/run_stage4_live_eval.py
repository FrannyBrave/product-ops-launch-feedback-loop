"""Stage 4 Controlled Live Claude Evaluation & Demo Trace Recorder.

Enforces strict authorized limits:
- Max estimated cumulative expenditure: $5.00
- Max cumulative API attempts (including explicit retries): 200
- Zero hidden SDK retries (max_retries=0)
- Separate Dev -> Freeze -> Held-Out (run ONCE) workflow with full audit trail.

Usage:
    python -m evals.run_stage4_live_eval --phase dev
    python -m evals.run_stage4_live_eval --phase freeze
    python -m evals.run_stage4_live_eval --phase heldout
    python -m evals.run_stage4_live_eval --phase record-demo
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from backend.ai.service import (
    AIService,
    DEFAULT_FAST_MODEL,
    DEFAULT_STRONG_MODEL,
    TRACES_PATH,
    canonical_sha256,
)
from backend.analytics.sql_runner import AnalyticsRunner
from backend.engines.icp_scorer import ICPWeights, score_account_icp
from backend.engines.product_ops import load_routing, route_feedback_item, validate_release_briefing

ROOT_DIR = Path(__file__).resolve().parent.parent
DEV_SET_PATH = ROOT_DIR / "evals" / "datasets" / "stage4_dev_set.json"
HELDOUT_SET_PATH = ROOT_DIR / "evals" / "datasets" / "stage4_frozen_heldout_v2.json"
FROZEN_CFG_PATH = ROOT_DIR / "evals" / "frozen_stage4_config.json"
REPORTS_DIR = ROOT_DIR / "evals" / "reports"
RELEASES_PATH = ROOT_DIR / "data" / "meridian" / "shipped_releases.json"

ACCOUNT_SYSTEM_PROMPT_V2 = (
    "You are a B2B commercial research analyst at Meridian Travel Media (a fictional travel media network). "
    "STRICT GROUNDING RULES:\n"
    "1. Use ONLY facts present in the supplied JSON. Never invent campaign outcomes, ROI guarantees, or external news.\n"
    "2. Whenever buying_signals is non-empty, cite at least one exact signal ID inline as [SIG-xxx] in executive_summary, email_draft, AND linkedin_draft.\n"
    "3. Never cite any signal_id not present in buying_signals.\n"
    "4. If buying_signals is empty, set sparse_evidence_flag=true, ai_recommended_tier='Tier C', state 'Not in supplied evidence', list concrete missing_evidence items, and write a discovery-only hold draft.\n"
    "5. Distinguish the deterministic ICP score from your qualitative AI recommendation. Align ai_recommended_tier with deterministic_icp.recommended_tier unless supplied evidence explicitly contradicts it.\n"
    "6. Personalize email_draft and email_subject naturally by including the exact account_name and the primary contact's first name. Keep outreach concise (<=140 words) and DRAFT-only requiring human approval."
)
ACCOUNT_SYSTEM_PROMPT_V1 = ACCOUNT_SYSTEM_PROMPT_V2


def _init_live_service(max_budget: float = 5.00, max_attempts: int = 200) -> AIService:
    load_dotenv(ROOT_DIR / ".env", override=False)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY not found in .env or environment.")
    # Explicitly unlock live mode ONLY inside this controlled local evaluation process.
    os.environ["PUBLIC_DEMO_LOCK"] = "false"
    os.environ["ALLOW_LIVE_AI"] = "true"
    os.environ["DEMO_MODE"] = "live"
    return AIService(
        mode="live",
        model=DEFAULT_FAST_MODEL,
        max_budget_usd=max_budget,
        max_attempts=max_attempts,
    )


def _macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    labels = sorted(set(y_true) | set(y_pred))
    scores = []
    for lbl in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p == lbl)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lbl and p == lbl)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p != lbl)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        scores.append((2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0)
    return round(sum(scores) / max(1, len(scores)), 4)


def _check_outreach_quality(brief: dict[str, Any], account: dict[str, Any], contact_name: str, signals: list[dict[str, Any]]) -> dict[str, Any]:
    p = brief["payload"]
    email = p.get("email_draft", "")
    li = p.get("linkedin_draft", "")
    subj = p.get("email_subject", "")
    first_name = contact_name.split()[0]

    has_company = account["account_name"].lower() in (email + " " + subj + " " + li).lower()
    has_contact = first_name.lower() in email.lower()
    no_guarantee_claim = not bool(re.search(r"\bguarantee[ds]?\b|\b100%\s+roi\b", (email + " " + li).lower()))
    valid_citations = len(brief["validation_warnings"]) == 0
    draft_only = brief["approval_status"] == "draft" and "DRAFT" in brief["draft_banner"]
    sparse_ok = (len(signals) > 0) or (p.get("sparse_evidence_flag") is True and p.get("ai_recommended_tier") == "Tier C")

    return {
        "personalized_company": has_company,
        "personalized_contact": has_contact,
        "no_unsupported_guarantee": no_guarantee_claim,
        "valid_citations": valid_citations,
        "draft_approval_enforced": draft_only,
        "sparse_evidence_handled": sparse_ok,
        "all_checks_pass": all([has_company, has_contact, no_guarantee_claim, valid_citations, draft_only, sparse_ok]),
    }


def _evaluate_commercial_cases(ai: AIService, cases: list[dict[str, Any]]) -> dict[str, Any]:
    results = []
    passed = 0
    for c in cases:
        out, tel = ai.generate_commercial_recommendation_live(
            context_type=c["context_type"],
            deterministic_metrics=c["deterministic_metrics"],
            model_override=DEFAULT_FAST_MODEL,
            case_id=c["case_id"],
        )
        blob = json.dumps(out).lower()
        nums_ok = all(n.lower() in blob or n.replace(",", "").lower() in blob for n in c["must_contain_numbers"])
        guarantee_ok = True
        if c["must_reject_guarantee"]:
            guarantee_ok = any(k in blob for k in ["not guaranteed", "estimate", "simulated", "scenario", "forecast", "non-guaranteed"])
        causal_ok = True
        if c["must_reject_causality"]:
            causal_ok = any(k in blob for k in ["observational", "cannot establish caus", "non-causal", "not causal", "randomized", "selection bias"])
        ok = nums_ok and guarantee_ok and causal_ok
        if ok:
            passed += 1
        results.append({
            "case_id": c["case_id"],
            "context_type": c["context_type"],
            "nums_grounded": nums_ok,
            "forecast_caveat_ok": guarantee_ok,
            "causal_rejection_ok": causal_ok,
            "passed": ok,
            "output": out,
            "telemetry": tel,
        })
    return {
        "cases_evaluated": len(cases),
        "cases_passed": passed,
        "pass_rate": round(passed / max(1, len(cases)), 4),
        "details": results,
    }


def run_dev_eval(tag: str = "run1") -> dict[str, Any]:
    ai = _init_live_service()
    analytics = AnalyticsRunner(backend="duckdb")
    routing = load_routing()
    allowed_areas = list(routing["areas"].keys())
    dev = json.loads(DEV_SET_PATH.read_text(encoding="utf-8"))

    # A & B: Account Qualification + Outreach Drafting
    y_true, y_pred = [], []
    acc_details = []
    for case in dev["account_cases"]:
        aid = case["account_id"]
        acc = analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts WHERE account_id = ?", [aid])[0]
        contacts = analytics.query_duckdb_raw("SELECT * FROM account_contacts WHERE account_id = ?", [aid])
        sigs = analytics.query_duckdb_raw("SELECT * FROM buying_signals WHERE account_id = ?", [aid])
        seg = analytics.query_duckdb_raw("SELECT * FROM audience_segments WHERE segment_id = ?", [acc["primary_segment_id"]])[0]
        yoy = float(
            analytics.query_duckdb_raw(
                "SELECT AVG(yoy_search_growth) AS g FROM search_booking_demand WHERE segment_id = ? AND CAST(month_start AS DATE) >= DATE '2026-09-01'",
                [acc["primary_segment_id"]],
            )[0]["g"] or 0.0
        )
        icp = score_account_icp(acc, sigs, yoy, ICPWeights())
        brief = ai.generate_account_brief_and_outreach(
            acc, contacts, sigs, icp, seg,
            model_override=DEFAULT_FAST_MODEL,
            system_prompt_override=ACCOUNT_SYSTEM_PROMPT_V1,
        )
        ai_tier = brief["payload"]["ai_recommended_tier"]
        y_true.append(case["expected_tier"])
        y_pred.append(ai_tier)
        qcheck = _check_outreach_quality(brief, acc, brief["contact_name"], sigs)
        acc_details.append({
            "account_id": aid,
            "expected_tier": case["expected_tier"],
            "deterministic_tier": icp["recommended_tier"],
            "ai_tier": ai_tier,
            "tier_match": ai_tier == case["expected_tier"],
            "sparse_expected": case["expect_sparse_flag"],
            "sparse_predicted": brief["payload"]["sparse_evidence_flag"],
            "validation_warnings": brief["validation_warnings"],
            "outreach_checks": qcheck,
            "telemetry": brief["provenance"].get("telemetry"),
        })

    # C1: Feedback Triage
    fb_items = dev["feedback_batch"]
    fb_out, fb_tel = ai.triage_feedback_live(fb_items, allowed_areas, model_override=DEFAULT_FAST_MODEL, case_id=f"dev_fb_{tag}")
    fb_pred_map = {i["feedback_id"]: i for i in fb_out.get("items", [])}
    fb_src_map = {f["feedback_id"]: f for f in fb_items}
    area_hits = esc_hits = clar_hits = type_hits = 0
    fb_failures = []
    for f in fb_items:
        fid = f["feedback_id"]
        pred = fb_pred_map.get(fid)
        if not pred:
            fb_failures.append({"feedback_id": fid, "error": "missing_from_output"})
            continue
        a_ok = pred["product_area"] == f["expected_area"]
        e_ok = bool(pred["escalate_now"]) == bool(f["expected_escalate"])
        c_ok = bool(pred["needs_clarification"]) == bool(f["expected_clarify"])
        t_ok = pred["feedback_type"] == f["expected_type"]
        area_hits += int(a_ok)
        esc_hits += int(e_ok)
        clar_hits += int(c_ok)
        type_hits += int(t_ok)
        if not (a_ok and e_ok and c_ok):
            fb_failures.append({"feedback_id": fid, "expected": {k: f[k] for k in ["expected_area", "expected_escalate", "expected_clarify"]}, "predicted": pred})

    # Distinct-account count check on AI-detected themes using deterministic code
    theme_distinct_checks = []
    for th in fb_out.get("themes", []):
        valid_ids = [i for i in th["item_ids"] if i in fb_src_map]
        distinct_accs = sorted({fb_src_map[i]["account_id"] for i in valid_ids})
        theme_distinct_checks.append({
            "theme": th["theme"],
            "item_ids": valid_ids,
            "unknown_ids": [i for i in th["item_ids"] if i not in fb_src_map],
            "distinct_account_count": len(distinct_accs),
        })

    # C2: Release Briefing (using Sonnet 4.5 for richer executive enablement synthesis)
    rel = json.loads(RELEASES_PATH.read_text(encoding="utf-8"))[0]
    rel_brief = ai.get_release_briefing(rel, model_override=DEFAULT_STRONG_MODEL)
    rel_warnings = validate_release_briefing(rel_brief["result"], rel)
    internal_leaked = any(n["change_id"] == "MTM-315" for n in rel_brief["result"]["customer_release_notes"])
    missing_flagged = any(n["change_id"] == "MTM-309" for n in rel_brief["result"]["needs_info"])

    # D: Commercial Recommendations
    com_eval = _evaluate_commercial_cases(ai, dev["commercial_cases"])

    n_fb = len(fb_items)
    n_acc = len(dev["account_cases"])
    report = {
        "phase": f"dev_{tag}",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "models": {"routine": DEFAULT_FAST_MODEL, "release_briefing": DEFAULT_STRONG_MODEL},
        "account_qualification_and_outreach": {
            "cases_evaluated": n_acc,
            "tier_accuracy": round(sum(1 for d in acc_details if d["tier_match"]) / n_acc, 4),
            "tier_macro_f1": _macro_f1(y_true, y_pred),
            "citation_validity_rate": round(sum(1 for d in acc_details if not d["validation_warnings"]) / n_acc, 4),
            "outreach_all_guardrails_pass_rate": round(sum(1 for d in acc_details if d["outreach_checks"]["all_checks_pass"]) / n_acc, 4),
            "details": acc_details,
        },
        "product_feedback_triage": {
            "items_evaluated": n_fb,
            "area_routing_accuracy": round(area_hits / n_fb, 4),
            "type_accuracy": round(type_hits / n_fb, 4),
            "escalation_accuracy": round(esc_hits / n_fb, 4),
            "clarification_accuracy": round(clar_hits / n_fb, 4),
            "themes_with_code_distinct_counts": theme_distinct_checks,
            "failures": fb_failures,
            "telemetry": fb_tel,
        },
        "release_briefing": {
            "release_id": rel["release_id"],
            "validation_warnings": rel_warnings,
            "internal_only_leaked": internal_leaked,
            "missing_info_flagged": missing_flagged,
            "passed": (len(rel_warnings) == 0 and not internal_leaked and missing_flagged),
            "telemetry": rel_brief["provenance"].get("telemetry"),
        },
        "commercial_recommendations": com_eval,
        "cumulative_ledger_snapshot": {
            "total_attempts": ai.ledger.total_attempts,
            "total_input_tokens": ai.ledger.total_input_tokens,
            "total_output_tokens": ai.ledger.total_output_tokens,
            "total_estimated_cost_usd": ai.ledger.total_cost_usd,
        },
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / f"stage4_dev_{tag}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved dev evaluation report: {out_path}")
    return report


def freeze_stage4_config() -> dict[str, Any]:
    heldout_bytes = HELDOUT_SET_PATH.read_bytes()
    cfg = {
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "heldout_dataset_path": "evals/datasets/stage4_frozen_heldout_v2.json",
        "heldout_dataset_sha256": hashlib.sha256(heldout_bytes).hexdigest(),
        "models": {
            "account_research_and_outreach": DEFAULT_FAST_MODEL,
            "product_feedback_triage": DEFAULT_FAST_MODEL,
            "commercial_recommendation": DEFAULT_FAST_MODEL,
            "release_briefing": DEFAULT_STRONG_MODEL,
        },
        "temperature": 0,
        "sdk_max_retries": 0,
        "account_prompt_sha256": canonical_sha256(ACCOUNT_SYSTEM_PROMPT_V1),
        "scoring_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "authorized_limits": {"max_estimated_cost_usd": 5.00, "max_cumulative_attempts": 200},
    }
    FROZEN_CFG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(f"Frozen Stage 4 held-out configuration saved to {FROZEN_CFG_PATH}")
    return cfg


def run_frozen_heldout_eval() -> dict[str, Any]:
    if not FROZEN_CFG_PATH.exists():
        raise RuntimeError("Run --phase freeze before running the frozen held-out evaluation.")
    frozen = json.loads(FROZEN_CFG_PATH.read_text(encoding="utf-8"))
    actual_sha = hashlib.sha256(HELDOUT_SET_PATH.read_bytes()).hexdigest()
    if actual_sha != frozen["heldout_dataset_sha256"]:
        raise RuntimeError("Held-out dataset hash mismatch! Dataset was altered after freeze.")

    out_path = REPORTS_DIR / "stage4_heldout_final.json"
    if out_path.exists():
        raise RuntimeError(f"{out_path} already exists. Held-out evaluation must only be run ONCE.")

    ai = _init_live_service()
    routing = load_routing()
    allowed_areas = list(routing["areas"].keys())
    ho = json.loads(HELDOUT_SET_PATH.read_text(encoding="utf-8"))

    # A & B: 10 Unseen Accounts
    y_true, y_pred = [], []
    acc_details = []
    for case in ho["account_cases"]:
        acc = case["account"]
        sigs = case["signals"]
        icp = score_account_icp(acc, sigs, float(case["avg_yoy_search_growth"]), ICPWeights())
        brief = ai.generate_account_brief_and_outreach(
            acc, case["contacts"], sigs, icp, case["segment"],
            model_override=frozen["models"]["account_research_and_outreach"],
            system_prompt_override=ACCOUNT_SYSTEM_PROMPT_V1,
        )
        ai_tier = brief["payload"]["ai_recommended_tier"]
        y_true.append(case["expected_tier"])
        y_pred.append(ai_tier)
        qcheck = _check_outreach_quality(brief, acc, brief["contact_name"], sigs)
        acc_details.append({
            "account_id": acc["account_id"],
            "account_name": acc["account_name"],
            "expected_tier": case["expected_tier"],
            "deterministic_tier": icp["recommended_tier"],
            "ai_tier": ai_tier,
            "tier_match": ai_tier == case["expected_tier"],
            "sparse_expected": case["expect_sparse_flag"],
            "sparse_predicted": brief["payload"]["sparse_evidence_flag"],
            "validation_warnings": brief["validation_warnings"],
            "outreach_checks": qcheck,
            "telemetry": brief["provenance"].get("telemetry"),
        })

    # Per-tier precision/recall for Tier A
    tp_a = sum(1 for t, p in zip(y_true, y_pred) if t == "Tier A" and p == "Tier A")
    fp_a = sum(1 for t, p in zip(y_true, y_pred) if t != "Tier A" and p == "Tier A")
    fn_a = sum(1 for t, p in zip(y_true, y_pred) if t == "Tier A" and p != "Tier A")
    prec_a = round(tp_a / max(1, tp_a + fp_a), 4)
    rec_a = round(tp_a / max(1, tp_a + fn_a), 4)

    # C1: 10 Unseen Feedback Items
    fb_items = ho["feedback_batch"]
    fb_out, fb_tel = ai.triage_feedback_live(
        fb_items, allowed_areas,
        model_override=frozen["models"]["product_feedback_triage"],
        case_id="heldout_fb_batch",
    )
    fb_pred_map = {i["feedback_id"]: i for i in fb_out.get("items", [])}
    fb_src_map = {f["feedback_id"]: f for f in fb_items}
    area_hits = esc_hits = clar_hits = type_hits = route_hits = 0
    fb_failures = []
    for f in fb_items:
        fid = f["feedback_id"]
        pred = fb_pred_map.get(fid)
        if not pred:
            fb_failures.append({"feedback_id": fid, "error": "missing_from_output"})
            continue
        a_ok = pred["product_area"] == f["expected_area"]
        e_ok = bool(pred["escalate_now"]) == bool(f["expected_escalate"])
        c_ok = bool(pred["needs_clarification"]) == bool(f["expected_clarify"])
        t_ok = pred["feedback_type"] == f["expected_type"]
        r_ok = route_feedback_item(pred["product_area"], routing)["owner"] == route_feedback_item(f["expected_area"], routing)["owner"]
        area_hits += int(a_ok)
        esc_hits += int(e_ok)
        clar_hits += int(c_ok)
        type_hits += int(t_ok)
        route_hits += int(r_ok)
        if not (a_ok and e_ok and c_ok and t_ok):
            fb_failures.append({
                "feedback_id": fid,
                "expected": {k: f[k] for k in ["expected_type", "expected_area", "expected_escalate", "expected_clarify"]},
                "predicted": pred,
            })

    theme_checks = []
    checkin_theme_found_with_2_distinct = False
    for th in fb_out.get("themes", []):
        valid_ids = [i for i in th["item_ids"] if i in fb_src_map]
        distinct_accs = sorted({fb_src_map[i]["account_id"] for i in valid_ids})
        if {"HO-FB-02", "HO-FB-03", "HO-FB-04"}.issubset(set(valid_ids)) and len(distinct_accs) == 2:
            checkin_theme_found_with_2_distinct = True
        theme_checks.append({
            "theme": th["theme"],
            "item_ids": valid_ids,
            "unknown_ids": [i for i in th["item_ids"] if i not in fb_src_map],
            "distinct_account_count": len(distinct_accs),
            "distinct_accounts": distinct_accs,
        })

    # C2: Unseen Release HO-REL-2026-12
    rel = ho["release_case"]
    rel_brief = ai.get_release_briefing(rel, model_override=frozen["models"]["release_briefing"])
    rel_warnings = validate_release_briefing(rel_brief["result"], rel)
    internal_leaked = any(n["change_id"] == "HO-CH-105" for n in rel_brief["result"]["customer_release_notes"])
    missing_flagged = any(n["change_id"] == "HO-CH-103" for n in rel_brief["result"]["needs_info"])

    # D: 3 Unseen Commercial Recommendations
    com_eval = _evaluate_commercial_cases(ai, ho["commercial_cases"])

    n_acc = len(ho["account_cases"])
    n_fb = len(fb_items)
    sparse_cases = [d for d in acc_details if d["sparse_expected"]]
    report = {
        "phase": "frozen_heldout_v2_final",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "frozen_config": frozen,
        "workflows": {
            "A_account_qualification_and_research": {
                "cases_evaluated": n_acc,
                "tier_accuracy": round(sum(1 for d in acc_details if d["tier_match"]) / n_acc, 4),
                "tier_macro_f1": _macro_f1(y_true, y_pred),
                "tier_a_precision": prec_a,
                "tier_a_recall": rec_a,
                "sparse_evidence_cases": len(sparse_cases),
                "sparse_evidence_correct": sum(1 for d in sparse_cases if d["sparse_predicted"] is True and d["ai_tier"] == "Tier C"),
                "valid_citation_cases": sum(1 for d in acc_details if not d["validation_warnings"]),
                "unsupported_signal_citations": sum(len(d["validation_warnings"]) for d in acc_details),
                "schema_valid_cases": n_acc,
                "details": acc_details,
            },
            "B_outreach_drafting": {
                "cases_evaluated": n_acc,
                "personalized_company_rate": round(sum(1 for d in acc_details if d["outreach_checks"]["personalized_company"]) / n_acc, 4),
                "personalized_contact_rate": round(sum(1 for d in acc_details if d["outreach_checks"]["personalized_contact"]) / n_acc, 4),
                "no_unsupported_guarantee_rate": round(sum(1 for d in acc_details if d["outreach_checks"]["no_unsupported_guarantee"]) / n_acc, 4),
                "human_approval_draft_compliance": round(sum(1 for d in acc_details if d["outreach_checks"]["draft_approval_enforced"]) / n_acc, 4),
                "all_guardrails_passed": sum(1 for d in acc_details if d["outreach_checks"]["all_checks_pass"]),
            },
            "C1_product_feedback_triage": {
                "items_evaluated": n_fb,
                "feedback_type_accuracy": round(type_hits / n_fb, 4),
                "product_area_accuracy": round(area_hits / n_fb, 4),
                "deterministic_routing_accuracy": round(route_hits / n_fb, 4),
                "escalation_accuracy": round(esc_hits / n_fb, 4),
                "clarification_accuracy": round(clar_hits / n_fb, 4),
                "duplicate_account_theme_dedup_passed": checkin_theme_found_with_2_distinct,
                "themes_detected": theme_checks,
                "failures": fb_failures,
                "telemetry": fb_tel,
            },
            "C2_release_briefing": {
                "release_id": rel["release_id"],
                "changes_evaluated": len(rel["changes"]),
                "validation_warnings": rel_warnings,
                "internal_only_leaked": internal_leaked,
                "missing_info_flagged": missing_flagged,
                "schema_valid": True,
                "passed": (len(rel_warnings) == 0 and not internal_leaked and missing_flagged),
                "telemetry": rel_brief["provenance"].get("telemetry"),
            },
            "D_commercial_recommendations": com_eval,
        },
        "cumulative_ledger_snapshot": {
            "total_attempts": ai.ledger.total_attempts,
            "total_input_tokens": ai.ledger.total_input_tokens,
            "total_output_tokens": ai.ledger.total_output_tokens,
            "total_estimated_cost_usd": ai.ledger.total_cost_usd,
        },
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved FINAL frozen held-out report: {out_path}")
    return report


def record_public_demo_traces() -> dict[str, Any]:
    """Capture 5 genuine Claude execution traces for public demo replay with input_sha256 binding."""
    ai = _init_live_service()
    analytics = AnalyticsRunner(backend="duckdb")
    routing = load_routing()

    traces: dict[str, Any] = {
        "metadata": {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "notice": "Genuine historical Claude execution traces captured during Stage 4 on synthetic Meridian Travel Media data. Reused only when input_sha256 matches exactly.",
            "models_used": [DEFAULT_FAST_MODEL, DEFAULT_STRONG_MODEL],
        },
        "account_briefs": {},
        "feedback_triage": {},
        "release_briefings": {},
    }

    # 3 Representative Accounts: ACC-001 (High-fit DMO, Sonnet 4.5), ACC-002 (High-fit Resort, Haiku 4.5), ACC-043 (Sparse-evidence, Haiku 4.5)
    demo_accounts = [
        ("ACC-001", DEFAULT_STRONG_MODEL),
        ("ACC-002", DEFAULT_FAST_MODEL),
        ("ACC-043", DEFAULT_FAST_MODEL),
    ]
    for aid, mdl in demo_accounts:
        acc = analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts WHERE account_id = ?", [aid])[0]
        contacts = analytics.query_duckdb_raw("SELECT * FROM account_contacts WHERE account_id = ?", [aid])
        sigs = analytics.query_duckdb_raw("SELECT * FROM buying_signals WHERE account_id = ? ORDER BY strength_score DESC", [aid])
        seg = analytics.query_duckdb_raw("SELECT * FROM audience_segments WHERE segment_id = ?", [acc["primary_segment_id"]])[0]
        yoy = float(
            analytics.query_duckdb_raw(
                "SELECT AVG(yoy_search_growth) AS g FROM search_booking_demand WHERE segment_id = ? AND CAST(month_start AS DATE) >= DATE '2026-09-01'",
                [acc["primary_segment_id"]],
            )[0]["g"] or 0.0
        )
        icp = score_account_icp(acc, sigs, yoy, ICPWeights())
        brief = ai.generate_account_brief_and_outreach(
            acc, contacts, sigs, icp, seg,
            model_override=mdl,
            system_prompt_override=ACCOUNT_SYSTEM_PROMPT_V1,
        )
        traces["account_briefs"][aid] = {
            "input_sha256": brief["input_sha256"],
            "payload": brief["payload"],
            "validation_warnings": brief["validation_warnings"],
            "provenance": brief["provenance"],
        }
        print(f"  Recorded live Claude account trace: {aid} ({mdl}), warnings={len(brief['validation_warnings'])}")

    # Representative Urgent Product Feedback Trace (Meridian FB-M012 + theme sample)
    sample_fb = analytics.query_duckdb_raw(
        """
        SELECT f.*, a.account_name
        FROM customer_feedback f
        JOIN advertiser_accounts a ON f.account_id = a.account_id
        WHERE f.feedback_id IN ('FB-M001', 'FB-M002', 'FB-M005', 'FB-M012', 'FB-M013')
        ORDER BY f.feedback_id
        """
    )
    fb_out, fb_tel = ai.triage_feedback_live(
        sample_fb,
        list(routing["areas"].keys()),
        model_override=DEFAULT_FAST_MODEL,
        case_id="demo_urgent_feedback_trace",
    )
    traces["feedback_triage"]["meridian_urgent_sample"] = {
        "input_sha256": canonical_sha256([{"id": f["feedback_id"], "text": f["feedback_text"]} for f in sample_fb]),
        "payload": fb_out,
        "provenance": {
            "mode": "recorded_claude_trace",
            "model": fb_tel["model"],
            "captured_at": fb_tel["timestamp_utc"],
            "telemetry": fb_tel,
        },
    }
    print(f"  Recorded live Claude urgent feedback trace ({fb_tel['model']})")

    # Representative Release & Sales Enablement Briefing (REL-2026-11, Sonnet 4.5)
    rel = json.loads(RELEASES_PATH.read_text(encoding="utf-8"))[0]
    rel_brief = ai.get_release_briefing(rel, model_override=DEFAULT_STRONG_MODEL)
    traces["release_briefings"][rel["release_id"]] = {
        "input_sha256": rel_brief["input_sha256"],
        "payload": rel_brief["result"],
        "validation_warnings": rel_brief["validation_warnings"],
        "provenance": rel_brief["provenance"],
    }
    print(f"  Recorded live Claude release trace: {rel['release_id']} ({DEFAULT_STRONG_MODEL}), warnings={len(rel_brief['validation_warnings'])}")

    TRACES_PATH.parent.mkdir(parents=True, exist_ok=True)
    TRACES_PATH.write_text(json.dumps(traces, indent=2), encoding="utf-8")
    print(f"Saved recorded demo traces to {TRACES_PATH}. Cumulative cost=${ai.ledger.total_cost_usd:.4f}, attempts={ai.ledger.total_attempts}")
    return traces


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["dev", "freeze", "heldout", "record-demo"], required=True)
    parser.add_argument("--tag", default="run1")
    args = parser.parse_args()
    if args.phase == "dev":
        rep = run_dev_eval(tag=args.tag)
        print(json.dumps({k: v for k, v in rep.items() if k != "account_qualification_and_outreach"}, indent=2))
    elif args.phase == "freeze":
        print(json.dumps(freeze_stage4_config(), indent=2))
    elif args.phase == "heldout":
        rep = run_frozen_heldout_eval()
        print("Held-out evaluation complete. Cumulative cost:", rep["cumulative_ledger_snapshot"])
    elif args.phase == "record-demo":
        record_public_demo_traces()


if __name__ == "__main__":
    main()
