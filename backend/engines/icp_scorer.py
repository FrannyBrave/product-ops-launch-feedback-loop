"""Deterministic Ideal Customer Profile (ICP) scoring & prioritization engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

AS_OF_DATE = date(2026, 11, 28)

VERTICAL_FIT_SCORES = {
    "DMO": 95.0,
    "Hotel & Resort": 92.0,
    "Airline": 90.0,
    "Travel Fintech": 84.0,
    "Cruise & Mobility": 80.0,
}


@dataclass
class ICPWeights:
    vertical_fit: float = 0.25
    search_demand_spike: float = 0.30
    budget_potential: float = 0.25
    signal_recency: float = 0.20

    def normalized(self) -> "ICPWeights":
        total = self.vertical_fit + self.search_demand_spike + self.budget_potential + self.signal_recency
        if total <= 0:
            return ICPWeights()
        return ICPWeights(
            vertical_fit=self.vertical_fit / total,
            search_demand_spike=self.search_demand_spike / total,
            budget_potential=self.budget_potential / total,
            signal_recency=self.signal_recency / total,
        )


def score_account_icp(
    account: dict[str, Any],
    signals: list[dict[str, Any]],
    avg_yoy_search_growth: float,
    weights: ICPWeights | None = None,
) -> dict[str, Any]:
    """Deterministically score an advertiser account on a 0-100 scale."""
    w = (weights or ICPWeights()).normalized()

    v_score = VERTICAL_FIT_SCORES.get(account.get("vertical", ""), 70.0)

    # Search demand spike: 0% -> 20, 45%+ -> 100
    demand_score = min(100.0, max(15.0, 20.0 + (avg_yoy_search_growth * 180.0)))

    # Budget potential: $100K -> 25, $700K+ -> 100
    pot = float(account.get("annual_media_potential_usd", 0.0))
    budget_score = min(100.0, max(15.0, (pot / 700_000.0) * 100.0))

    # Signal recency & strength
    if not signals:
        recency_score = 0.0
        latest_days_ago = None
    else:
        parsed_dates = [date.fromisoformat(str(s["signal_date"])[:10]) for s in signals]
        latest_days_ago = min((AS_OF_DATE - d).days for d in parsed_dates)
        max_strength = max(float(s.get("strength_score", 50)) for s in signals)
        freshness = max(20.0, 100.0 - (latest_days_ago * 1.1))
        recency_score = min(100.0, 0.55 * max_strength + 0.45 * freshness)

    composite = round(
        w.vertical_fit * v_score
        + w.search_demand_spike * demand_score
        + w.budget_potential * budget_score
        + w.signal_recency * recency_score,
        1,
    )

    if composite >= 78.0 and len(signals) > 0:
        tier = "Tier A"
    elif composite >= 58.0 and len(signals) > 0:
        tier = "Tier B"
    else:
        tier = "Tier C"

    return {
        "icp_score": composite,
        "recommended_tier": tier,
        "has_sufficient_evidence": len(signals) > 0,
        "latest_signal_days_ago": latest_days_ago,
        "components": {
            "vertical_fit": round(v_score, 1),
            "search_demand_spike": round(demand_score, 1),
            "budget_potential": round(budget_score, 1),
            "signal_recency": round(recency_score, 1),
        },
        "weights_applied": {
            "vertical_fit": round(w.vertical_fit, 3),
            "search_demand_spike": round(w.search_demand_spike, 3),
            "budget_potential": round(w.budget_potential, 3),
            "signal_recency": round(w.signal_recency, 3),
        },
    }
