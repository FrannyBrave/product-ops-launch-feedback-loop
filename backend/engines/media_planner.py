"""Transparent deterministic media-plan scenario calculator.

All impression, click, conversion, CPA, and ROAS figures are calculated deterministically
from historical segment benchmarks and placement multipliers—never invented by AI.
Always emits explicit uncertainty bounds and a non-guarantee disclaimer.
"""

from __future__ import annotations

import math
from typing import Any

PLACEMENT_MULTIPLIERS: dict[str, dict[str, float]] = {
    "app_native_search": {
        "label": "Meridian App Native Search",
        "cpm_mult": 1.00,
        "ctr_mult": 1.08,
        "cvr_mult": 1.05,
    },
    "partner_booking_confirm": {
        "label": "White-Label Partner Booking Confirmation",
        "cpm_mult": 1.12,
        "ctr_mult": 0.96,
        "cvr_mult": 1.15,
    },
    "destination_takeover": {
        "label": "High-Impact Destination Takeover",
        "cpm_mult": 1.25,
        "ctr_mult": 1.18,
        "cvr_mult": 0.94,
    },
}

NON_GUARANTEE_DISCLAIMER = (
    "Simulated scenario estimate based on Meridian Travel Media synthetic historical segment benchmarks. "
    "Actual campaign impressions, clicks, bookings, and ROAS vary by creative quality, seasonality, "
    "pricing competitiveness, and inventory availability. Estimates are not guaranteed advertising outcomes."
)


# (cpm_factor, ctr_factor, cvr_factor) applied to the placement-adjusted base benchmarks.
SCENARIO_FACTORS: dict[str, tuple[float, float, float]] = {
    "conservative": (1.10, 0.90, 0.85),
    "base": (1.00, 1.00, 1.00),
    "upside": (0.92, 1.10, 1.15),
}


def _efficiency(cpm_f: float, ctr_f: float, cvr_f: float) -> float:
    """Conversions per dollar relative to base (impressions/$ scale with 1/CPM)."""
    return (ctr_f * cvr_f) / cpm_f


def _scenario_label(name: str, cpm_f: float, ctr_f: float, cvr_f: float) -> str:
    def pct(x: float) -> str:
        return f"{(x - 1.0) * 100:+.0f}%"

    return (
        f"{name} (CPM {pct(cpm_f)}, CTR {pct(ctr_f)}, CVR {pct(cvr_f)} ≈ "
        f"{pct(_efficiency(cpm_f, ctr_f, cvr_f))} conversions per $)"
    )


def simulate_media_plan(
    segment: dict[str, Any],
    budget_usd: float,
    flight_weeks: int,
    placement_mix: str = "app_native_search",
) -> dict[str, Any]:
    if not math.isfinite(budget_usd) or budget_usd <= 0:
        raise ValueError("budget_usd must be a positive, finite number.")
    if flight_weeks < 1 or flight_weeks > 52:
        raise ValueError("flight_weeks must be between 1 and 52.")

    placement = PLACEMENT_MULTIPLIERS.get(placement_mix, PLACEMENT_MULTIPLIERS["app_native_search"])
    raw_cpm = segment.get("realized_ecpm") if segment.get("realized_ecpm") is not None else segment.get("benchmark_cpm")
    raw_ctr = segment.get("realized_ctr") if segment.get("realized_ctr") is not None else segment.get("benchmark_ctr")
    raw_cvr = segment.get("realized_cvr") if segment.get("realized_cvr") is not None else segment.get("benchmark_cvr")
    base_cpm = float(raw_cpm)
    base_ctr = float(raw_ctr)
    base_cvr = float(raw_cvr)
    avg_booking_val = float(segment.get("avg_booking_value_usd", 900.0))
    trailing_3m_searches = int(segment.get("trailing_3m_searches", 900_000))

    effective_cpm = round(base_cpm * placement["cpm_mult"], 2)
    effective_ctr = round(base_ctr * placement["ctr_mult"], 5)
    effective_cvr = round(base_cvr * placement["cvr_mult"], 5)

    # Addressable inventory capacity over the flight window (~2.2 ad impressions per search)
    monthly_searches = trailing_3m_searches / 3.0
    flight_months = flight_weeks / 4.33
    addressable_impressions = int(monthly_searches * flight_months * 2.2)

    def _compute_scenario(label: str, cpm_f: float, ctr_f: float, cvr_f: float) -> dict[str, Any]:
        s_cpm = round(effective_cpm * cpm_f, 2)
        if s_cpm <= 0:
            raise ValueError("effective_cpm must be positive.")
        s_ctr = max(0.0, effective_ctr * ctr_f)
        s_cvr = max(0.0, effective_cvr * cvr_f)
        unconstrained_impressions = int(round((budget_usd / s_cpm) * 1000.0))
        impressions = min(unconstrained_impressions, max(1, addressable_impressions))
        inventory_capped = unconstrained_impressions > addressable_impressions
        effective_spend_usd = round((impressions / 1000.0) * s_cpm, 2) if inventory_capped else round(budget_usd, 2)
        unspendable_budget_usd = round(max(0.0, budget_usd - effective_spend_usd), 2)
        clicks = int(round(impressions * s_ctr))
        conversions = max(0, int(round(clicks * s_cvr)))
        booking_value = round(conversions * avg_booking_val, 2)
        cpc = round(effective_spend_usd / clicks, 2) if clicks > 0 else None
        cpa = round(effective_spend_usd / conversions, 2) if conversions > 0 else None
        roas = round(booking_value / effective_spend_usd, 2) if effective_spend_usd > 0 else 0.0
        return {
            "scenario": label,
            "effective_cpm_usd": s_cpm,
            "ctr": round(s_ctr, 5),
            "cvr": round(s_cvr, 5),
            "unconstrained_impressions": unconstrained_impressions,
            "estimated_impressions": impressions,
            "inventory_capped": inventory_capped,
            "requested_budget_usd": round(budget_usd, 2),
            "effective_spend_usd": effective_spend_usd,
            "unspendable_budget_usd": unspendable_budget_usd,
            "budget_utilization_rate": round(effective_spend_usd / budget_usd, 4),
            "estimated_clicks": clicks,
            "estimated_cpc_usd": cpc,
            "estimated_conversions": conversions,
            "estimated_booking_value_usd": booking_value,
            "estimated_cpa_usd": cpa,
            "estimated_roas": roas,
        }

    conservative = _compute_scenario(_scenario_label("Conservative", *SCENARIO_FACTORS["conservative"]), *SCENARIO_FACTORS["conservative"])
    base = _compute_scenario("Base (Historical Benchmark)", *SCENARIO_FACTORS["base"])
    upside = _compute_scenario(_scenario_label("Upside", *SCENARIO_FACTORS["upside"]), *SCENARIO_FACTORS["upside"])

    inventory_utilization = round(base["estimated_impressions"] / max(1, addressable_impressions), 3)
    saturation_warning = None
    if inventory_utilization > 0.75:
        saturation_warning = (
            f"Requested budget utilizes {inventory_utilization * 100:.0f}% of estimated addressable flight inventory "
            f"({addressable_impressions:,} impressions). Consider extending flight duration or adding a second segment to limit frequency fatigue."
        )

    return {
        "segment_id": segment["segment_id"],
        "segment_name": segment["segment_name"],
        "travel_vertical": segment["travel_vertical"],
        "placement_mix": placement_mix,
        "placement_label": placement["label"],
        "inputs": {
            "budget_usd": round(budget_usd, 2),
            "flight_weeks": flight_weeks,
            "weekly_budget_usd": round(budget_usd / flight_weeks, 2),
        },
        "benchmarks_used": {
            "historical_ecpm_usd": base_cpm,
            "historical_ctr": base_ctr,
            "historical_cvr": base_cvr,
            "avg_booking_value_usd": avg_booking_val,
            "placement_cpm_multiplier": placement["cpm_mult"],
            "placement_ctr_multiplier": placement["ctr_mult"],
            "placement_cvr_multiplier": placement["cvr_mult"],
            "addressable_flight_impressions": addressable_impressions,
            "estimated_inventory_utilization": inventory_utilization,
        },
        "scenarios": {
            "conservative": conservative,
            "base": base,
            "upside": upside,
        },
        "formulas": {
            "impressions": "(budget_usd / effective_cpm) * 1000",
            "clicks": "impressions * (benchmark_ctr * placement_ctr_multiplier)",
            "conversions": "clicks * (benchmark_cvr * placement_cvr_multiplier)",
            "attributed_booking_value": "conversions * avg_booking_value_usd",
            "roas": "attributed_booking_value / effective_spend_usd (deliverable spend, not requested budget)",
            "effective_spend": "min(requested budget, addressable impressions / 1000 * effective_cpm)",
            "scenario_conversions_per_dollar_factor": "(ctr_factor * cvr_factor) / cpm_factor relative to base",
        },
        "scenario_factors": {
            k: {"cpm_factor": f[0], "ctr_factor": f[1], "cvr_factor": f[2], "conversions_per_dollar_vs_base": round(_efficiency(*f) - 1.0, 4)}
            for k, f in SCENARIO_FACTORS.items()
        },
        "assumptions": [
            f"Uses trailing historical segment benchmarks from {segment.get('historical_campaigns', 0)} Meridian campaigns (eCPM ${base_cpm:.2f}, CTR {base_ctr*100:.2f}%, CVR {base_cvr*100:.2f}%).",
            f"Applies {placement['label']} placement modifiers (CPM ×{placement['cpm_mult']:.2f}, CTR ×{placement['ctr_mult']:.2f}, CVR ×{placement['cvr_mult']:.2f}).",
            "Assumes creative assets and conversion tracking pixels are approved prior to flight start.",
            "Does not account for competitor auction spikes, major weather disruptions, or unannounced fare promotions.",
        ],
        "saturation_warning": saturation_warning,
        "disclaimer": NON_GUARANTEE_DISCLAIMER,
        "calculation_provenance": "deterministic_python_engine",
    }
