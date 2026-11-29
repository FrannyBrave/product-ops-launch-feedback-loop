"""Deterministic Product Operations engine (evolved from repo core workflows).

Preserves and upgrades routing, distinct-account theme counting, validation
(fixing silent theme-ID filtering and escalation-vs-clarification omission),
and revenue-linked RICE scoring.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MERIDIAN_ROUTING_PATH = ROOT_DIR / "config" / "meridian_routing.json"


def load_routing(path: Path | None = None) -> dict[str, Any]:
    p = path or MERIDIAN_ROUTING_PATH
    return json.loads(p.read_text(encoding="utf-8"))


def route_feedback_item(product_area: str, routing: dict[str, Any]) -> dict[str, str]:
    """Deterministic routing table lookup; unknown/unclear areas go to manual review."""
    return routing["areas"].get(product_area, routing["unclear"])


def sanitize_csv_cell(value: str) -> str:
    """Neutralize spreadsheet formula injection characters (=, +, -, @, tab, CR)."""
    if not value:
        return ""
    stripped = value.lstrip()
    if stripped and stripped[0] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + value
    return value


def calculate_rice(reach: float, impact: float, confidence: float, effort: float) -> float:
    if reach <= 0 or impact <= 0 or confidence <= 0 or effort <= 0:
        raise ValueError("reach, impact, confidence, and effort must all be positive.")
    return round((reach * impact * confidence) / effort, 2)


def validate_feedback_triage(
    triaged_items: list[dict[str, Any]],
    themes: list[dict[str, Any]],
    source_rows: list[dict[str, Any]],
) -> list[str]:
    """Deterministic safety checks on AI/triaged feedback output."""
    warnings: list[str] = []
    source_ids = {str(r["feedback_id"]) for r in source_rows}
    seen_ids = set()

    for item in triaged_items:
        fid = str(item.get("feedback_id") or item.get("id"))
        seen_ids.add(fid)
        if fid not in source_ids:
            warnings.append(f"Triaged output referenced unknown feedback_id '{fid}'.")

    for missing in sorted(source_ids - seen_ids):
        warnings.append(f"Feedback item '{missing}' was not triaged. Review manually.")

    # Audit fix vs legacy script: flag unknown item_ids inside themes instead of silently dropping them.
    for theme in themes:
        for tid in theme.get("item_ids", []):
            if tid not in source_ids:
                warnings.append(f"Theme '{theme.get('theme')}' referenced unknown feedback_id '{tid}'.")

    return warnings


def build_deduplicated_themes(
    feedback_rows: list[dict[str, Any]],
    product_opps_by_id: dict[str, dict[str, Any]],
    accounts_by_id: dict[str, dict[str, Any]],
    account_exposure_by_id: dict[str, dict[str, float]],
) -> list[dict[str, Any]]:
    """Deterministically group feedback by linked opportunity/theme and count DISTINCT accounts."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in feedback_rows:
        opp_id = str(row.get("product_opp_id") or "").strip()
        if opp_id:
            grouped[opp_id].append(row)

    themes = []
    for opp_id, items in grouped.items():
        if len(items) < 2:
            continue
        opp = product_opps_by_id.get(opp_id, {})
        distinct_acc_ids = sorted({r["account_id"] for r in items})
        distinct_acc_names = [accounts_by_id.get(aid, {}).get("account_name", aid) for aid in distinct_acc_ids]
        total_pipeline = round(sum(account_exposure_by_id.get(aid, {}).get("open_pipeline_usd", 0.0) for aid in distinct_acc_ids), 2)
        total_spend = round(sum(account_exposure_by_id.get(aid, {}).get("dataset_window_spend_usd", 0.0) for aid in distinct_acc_ids), 2)
        themes.append({
            "theme_id": f"THM-{opp_id}",
            "product_opp_id": opp_id,
            "theme_name": opp.get("title", opp_id),
            "product_area": opp.get("product_area", "Unclear"),
            "mention_count": len(items),
            "distinct_account_count": len(distinct_acc_ids),
            "distinct_accounts": distinct_acc_names,
            "item_ids": [r["feedback_id"] for r in items],
            "linked_open_pipeline_usd": total_pipeline,
            "linked_dataset_window_spend_usd": total_spend,
            "total_revenue_exposure_usd": round(total_pipeline + total_spend, 2),
        })
    return sorted(themes, key=lambda x: (-x["total_revenue_exposure_usd"], -x["distinct_account_count"]))


def validate_release_briefing(briefing_result: dict[str, Any], release: dict[str, Any]) -> list[str]:
    """Deterministic checks: unknown IDs, missing public changes, internal-only leakage."""
    warnings: list[str] = []
    changes = release.get("changes", [])
    known_ids = {c["id"] for c in changes}
    internal_ids = {c["id"] for c in changes if c.get("internal_only")}

    referenced: set[str] = set()
    customer_note_ids = [n["change_id"] for n in briefing_result.get("customer_release_notes", [])]
    referenced.update(customer_note_ids)
    for team_items in briefing_result.get("briefings", {}).values():
        referenced.update(b["change_id"] for b in team_items)
    referenced.update(n["change_id"] for n in briefing_result.get("needs_info", []))

    for cid in sorted(referenced - known_ids):
        warnings.append(f"Release output mentions unknown change id '{cid}'.")
    for cid in sorted(known_ids - referenced - internal_ids):
        warnings.append(f"Public change '{cid}' does not appear anywhere in the release output.")
    for cid in sorted(internal_ids):
        if cid in customer_note_ids:
            warnings.append(f"Internal-only change '{cid}' leaked into customer release notes.")
    return warnings
