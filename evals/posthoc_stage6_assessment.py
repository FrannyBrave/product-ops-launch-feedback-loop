"""Stage 6 POST-HOC independent assessment of the frozen Stage 4 held-out results (zero API calls).

This does NOT modify or replace any historical artifact. It re-reads the frozen held-out
dataset and the saved held-out report, applies the corrected Stage 6 scoring logic
(`evals/scoring_v2.py`), adds class distributions / baselines, and records reviewer
judgments that cannot be automated. Output: evals/reviews/stage6_posthoc_assessment.json

Usage:
    python -m evals.posthoc_stage6_assessment            # print
    python -m evals.posthoc_stage6_assessment --write    # also (re)write the review file
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from evals.scoring_v2 import binary_metric, multiclass_metric, score_commercial_case, tier_agreement

ROOT_DIR = Path(__file__).resolve().parent.parent
HELDOUT_DATASET = ROOT_DIR / "evals" / "datasets" / "stage4_frozen_heldout_v2.json"
HELDOUT_REPORT = ROOT_DIR / "evals" / "reports" / "stage4_heldout_final.json"
OUT_PATH = ROOT_DIR / "evals" / "reviews" / "stage6_posthoc_assessment.json"

REVIEWER_JUDGMENTS = {
    "HO-COM-01": [
        "Invented operational thresholds not present in the supplied metrics ('within 48 hours', 'by day 35').",
        "Incorrect benchmark comparison: compares 27 days in the Proposal SALES stage against "
        "vertical_avg_signed_to_live_days (18.3), which measures post-sale CAMPAIGN ACTIVATION, not stage dwell.",
    ],
    "HO-COM-02": [
        "Recommends executing the full $120,000 budget although inventory caps deliverable spend at $41,570.42.",
        "Invented numeric guidance not present in the supplied metrics ('20–30% of budget', 'weeks 1–3').",
    ],
    "HO-COM-03": ["No substantive grounding failure identified: rejects causal claims and recommends a randomized test."],
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_assessment() -> dict[str, Any]:
    ho = json.loads(HELDOUT_DATASET.read_text(encoding="utf-8"))
    rep = json.loads(HELDOUT_REPORT.read_text(encoding="utf-8"))
    wf = rep["workflows"]

    # Feedback triage: the historical report saves full predictions only for failed items; all other items
    # matched every scored field, so their predictions equal the reference labels.
    failures = {f["feedback_id"]: f["predicted"] for f in wf["C1_product_feedback_triage"]["failures"] if "predicted" in f}
    items = ho["feedback_batch"]
    pred = {}
    for f in items:
        p = failures.get(f["feedback_id"])
        pred[f["feedback_id"]] = p or {
            "feedback_type": f["expected_type"],
            "product_area": f["expected_area"],
            "escalate_now": f["expected_escalate"],
            "needs_clarification": f["expected_clarify"],
        }

    feedback = {
        "n_items": len(items),
        "model_calls": 1,
        "note": "All items were classified in a single batched API call, so items are not independent inferences.",
        "product_area_classification": multiclass_metric(
            [f["expected_area"] for f in items], [pred[f["feedback_id"]]["product_area"] for f in items]
        ),
        "deterministic_routing": "Owner routing is a lookup from product_area and is not reported as a separate accuracy.",
        "feedback_type_classification": multiclass_metric(
            [f["expected_type"] for f in items], [pred[f["feedback_id"]]["feedback_type"] for f in items]
        ),
        "escalation": binary_metric(
            [bool(f["expected_escalate"]) for f in items], [bool(pred[f["feedback_id"]]["escalate_now"]) for f in items]
        ),
        "clarification": binary_metric(
            [bool(f["expected_clarify"]) for f in items], [bool(pred[f["feedback_id"]]["needs_clarification"]) for f in items]
        ),
    }

    commercial = []
    for case, det in zip(ho["commercial_cases"], wf["D_commercial_recommendations"]["details"]):
        scored = score_commercial_case(case, det["output"])
        scored["historical_frozen_keyword_pass"] = det["passed"]
        scored["reviewer_judgments"] = REVIEWER_JUDGMENTS.get(case["case_id"], [])
        commercial.append(scored)

    a = wf["A_account_qualification_and_research"]
    return {
        "assessment": "stage6_posthoc_independent_review",
        "status": "POST-HOC — not part of the frozen Stage 4 benchmark; historical scores are unchanged.",
        "inputs": {
            "heldout_dataset_sha256": _sha(HELDOUT_DATASET),
            "heldout_report_sha256": _sha(HELDOUT_REPORT),
        },
        "account_tier": {
            **tier_agreement(a["details"]),
            "sparse_evidence_cases": a["sparse_evidence_cases"],
            "sparse_evidence_note": "Zero-signal accounts are forced to Tier C by the deterministic scorer and by prompt rule 4 — a business rule, not inference.",
        },
        "outreach": {
            "historical_company_personalization": f"{round(wf['B_outreach_drafting']['personalized_company_rate'] * a['cases_evaluated'])}/{a['cases_evaluated']}",
            "verifiability": "Outreach text was not saved in the historical report (only pass/fail flags), so personalization cannot be independently re-verified.",
        },
        "feedback_triage": feedback,
        "release_briefing": {
            "historical_result": "0 ID-based validation warnings; internal-only HO-CH-105 ID absent from customer notes; HO-CH-103 flagged.",
            "verifiability": "Release output text was not saved in the historical report; the leak check is ID-based only and cannot be re-verified semantically.",
        },
        "commercial_recommendations": {
            "historical_frozen_result": f"{wf['D_commercial_recommendations']['cases_passed']}/{wf['D_commercial_recommendations']['cases_evaluated']} keyword-based checks",
            "posthoc_substantive_pass": f"{sum(1 for c in commercial if c['substantive_pass'])}/{len(commercial)}",
            "cases": commercial,
        },
        "historical_configuration_erratum": "Frozen config records temperature=0, but no historical API call set temperature; the provider default applied. See docs/EVALUATION_ERRATA.md.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    out = build_assessment()
    if args.write:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
