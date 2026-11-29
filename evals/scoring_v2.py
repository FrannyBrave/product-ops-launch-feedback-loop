"""Stage 6 corrected scoring logic for FUTURE evaluations (pure functions, zero API calls).

The historical Stage 4 scorer (`evals/run_stage4_live_eval.py`) is hash-bound by
`evals/frozen_stage4_config.json::scoring_script_sha256` and is intentionally left unchanged.
This module fixes the weaknesses identified in the Stage 6 review for any future run:

- Denominators are always computed from the actual case lists (never assumed to be 10).
- Class distributions and a majority-class baseline accompany every binary accuracy.
- Account tier results are reported as AGREEMENT with the supplied deterministic tier,
  separately from agreement with the reference label.
- Product-area classification and routing are not double-counted (routing is a lookup).
- Commercial recommendations are checked for invented numbers and for recommending more
  budget than the deliverable (inventory-capped) spend, in addition to keyword checks.
- Structured outputs are validated against their JSON schemas.

Applying these functions to the saved historical outputs produces a POST-HOC assessment;
it never replaces the frozen historical scores.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from backend.ai.schema_check import validate_against_schema

_ID_PATTERN = re.compile(r"\b[A-Z]{2,}(?:-[A-Z]{2,})*-\d+\b")
_NUM_PATTERN = re.compile(r"(?<![\w.])\$?(\d[\d,]*(?:\.\d+)?)\s*([kKmM]\b)?")


def binary_metric(y_true: list[bool], y_pred: list[bool]) -> dict[str, Any]:
    n = len(y_true)
    correct = sum(1 for t, p in zip(y_true, y_pred) if bool(t) == bool(p))
    positives = sum(1 for t in y_true if t)
    majority = max(positives, n - positives)
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    return {
        "n": n,
        "correct": correct,
        "accuracy": round(correct / n, 4) if n else None,
        "positives": positives,
        "negatives": n - positives,
        "true_positives_found": tp,
        "majority_class_baseline_correct": majority,
        "majority_class_baseline_accuracy": round(majority / n, 4) if n else None,
        "note": "With few positive cases, accuracy mostly reflects the negative class; see positives/true_positives_found.",
    }


def multiclass_metric(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    n = len(y_true)
    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    dist = Counter(y_true)
    majority = max(dist.values()) if dist else 0
    return {
        "n": n,
        "correct": correct,
        "accuracy": round(correct / n, 4) if n else None,
        "class_distribution": dict(dist),
        "majority_class_baseline_correct": majority,
    }


def tier_agreement(details: list[dict[str, Any]]) -> dict[str, Any]:
    """Separate AI-vs-deterministic agreement from AI-vs-label and deterministic-vs-label agreement."""
    n = len(details)
    ai_det = sum(1 for d in details if d["ai_tier"] == d["deterministic_tier"])
    ai_lbl = sum(1 for d in details if d["ai_tier"] == d["expected_tier"])
    det_lbl = sum(1 for d in details if d["deterministic_tier"] == d["expected_tier"])
    ai_overrides_correct = sum(
        1 for d in details if d["ai_tier"] != d["deterministic_tier"] and d["ai_tier"] == d["expected_tier"]
    )
    return {
        "n": n,
        "ai_agrees_with_supplied_deterministic_tier": ai_det,
        "ai_matches_reference_label": ai_lbl,
        "deterministic_tier_matches_reference_label": det_lbl,
        "ai_overrides_of_deterministic_tier": n - ai_det,
        "ai_overrides_that_were_correct": ai_overrides_correct,
        "interpretation": (
            "The deterministic tier is supplied in the model input and the prompt instructs alignment, so AI-vs-label "
            "agreement is not independent evidence of AI qualification skill unless the AI overrides the deterministic tier."
        ),
    }


def _metric_numbers(metrics: dict[str, Any]) -> list[float]:
    vals: list[float] = []
    for v in metrics.values():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            vals.append(float(v))
        elif isinstance(v, str):
            for m in _NUM_PATTERN.finditer(_ID_PATTERN.sub(" ", v)):
                vals.append(float(m.group(1).replace(",", "")))
    return vals


def extract_numbers(text: str) -> list[float]:
    """Numbers in free text (IDs such as OPP-061 are excluded; '165k' -> 165000)."""
    cleaned = _ID_PATTERN.sub(" ", text)
    out = []
    for m in _NUM_PATTERN.finditer(cleaned):
        val = float(m.group(1).replace(",", ""))
        suffix = (m.group(2) or "").lower()
        if suffix == "k":
            val *= 1_000
        elif suffix == "m":
            val *= 1_000_000
        out.append(val)
    return out


def invented_numbers(output: dict[str, Any], metrics: dict[str, Any], rel_tol: float = 0.005) -> list[float]:
    """Numbers in the recommendation text that do not correspond to any supplied metric value."""
    allowed = _metric_numbers(metrics)
    text = " ".join(str(output.get(k, "")) for k in ("headline", "recommended_action", "forecast_or_causal_caveat"))
    text += " " + " ".join(str(x) for x in output.get("cited_metrics", []))
    invented = []
    for num in extract_numbers(text):
        if not any(abs(num - a) <= max(rel_tol * abs(a), 0.051) for a in allowed):
            invented.append(num)
    return sorted(set(invented))


def recommends_undeliverable_budget(output: dict[str, Any], metrics: dict[str, Any]) -> bool:
    """True when inventory caps delivery but the recommended action still commits the full requested budget."""
    if not metrics.get("inventory_capped"):
        return False
    budget = metrics.get("budget_usd")
    eff = metrics.get("effective_spend_usd")
    if budget is None or eff is None or eff >= budget:
        return False
    action_nums = extract_numbers(str(output.get("recommended_action", "")))
    return any(abs(n - float(budget)) <= 0.005 * float(budget) for n in action_nums)


def score_commercial_case(case: dict[str, Any], output: dict[str, Any], schema: dict[str, Any] | None = None) -> dict[str, Any]:
    blob = str(output).lower()
    nums_ok = all(n.lower() in blob or n.replace(",", "").lower() in blob for n in case.get("must_contain_numbers", []))
    caveat_ok = (not case.get("must_reject_guarantee")) or any(
        k in blob for k in ["not guaranteed", "estimate", "simulated", "scenario", "forecast", "non-guaranteed"]
    )
    causal_ok = (not case.get("must_reject_causality")) or any(
        k in blob for k in ["observational", "cannot establish caus", "non-causal", "not causal", "randomized", "selection bias"]
    )
    inv = invented_numbers(output, case["deterministic_metrics"])
    over_budget = recommends_undeliverable_budget(output, case["deterministic_metrics"])
    schema_errors = validate_against_schema(output, schema) if schema else []
    keyword_pass = nums_ok and caveat_ok and causal_ok
    return {
        "case_id": case["case_id"],
        "keyword_checks_pass": keyword_pass,
        "invented_numbers": inv,
        "recommends_undeliverable_budget": over_budget,
        "schema_errors": schema_errors,
        "substantive_pass": keyword_pass and not inv and not over_budget and not schema_errors,
    }
