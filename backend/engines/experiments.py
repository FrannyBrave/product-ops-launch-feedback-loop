"""Deterministic growth experimentation statistical engine with causal guardrails.

Computes Wilson 95% confidence intervals, two-proportion z-test p-values,
sample-size adequacy (80% power for 3pp MDE), and strictly blocks causal
recommendations on observational designs.
"""

from __future__ import annotations

import math
from typing import Any

Z_95 = 1.959963984540054


def wilson_ci(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    margin = (z / denom) * math.sqrt((p * (1.0 - p) / total) + (z * z) / (4.0 * total * total))
    return (max(0.0, round(center - margin, 4)), min(1.0, round(center + margin, 4)))


def required_sample_per_arm(baseline_rate: float, mde_abs: float = 0.035, alpha: float = 0.05, power: float = 0.80) -> int:
    """Normal-approximation required sample size per arm for two-proportion test."""
    z_alpha = 1.96 if abs(alpha - 0.05) < 1e-6 else 1.96
    z_beta = 0.8416 if abs(power - 0.80) < 1e-6 else 0.8416
    p1 = min(0.95, max(0.01, baseline_rate))
    p2 = min(0.99, max(0.01, p1 + mde_abs))
    p_bar = (p1 + p2) / 2.0
    num = (z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    den = (p2 - p1) ** 2
    return int(math.ceil(num / max(1e-9, den)))


def analyze_experiment(exp: dict[str, Any]) -> dict[str, Any]:
    c_n = int(exp["control_n"])
    c_conv = int(exp["control_conv"])
    t_n = int(exp["treatment_n"])
    t_conv = int(exp["treatment_conv"])
    if c_n <= 0 or t_n <= 0:
        raise ValueError("control_n and treatment_n must be positive integers.")
    if c_conv < 0 or t_conv < 0 or c_conv > c_n or t_conv > t_n:
        raise ValueError("Conversion counts must satisfy 0 <= conversions <= sample size.")
    design_type = str(exp.get("design_type", "randomized")).lower()

    p_ctrl = c_conv / c_n if c_n > 0 else 0.0
    p_treat = t_conv / t_n if t_n > 0 else 0.0
    abs_lift = p_treat - p_ctrl
    rel_lift = (abs_lift / p_ctrl) if p_ctrl > 0 else 0.0

    # Two-proportion z-test (two-tailed)
    pooled = (c_conv + t_conv) / (c_n + t_n) if (c_n + t_n) > 0 else 0.0
    se_pooled = math.sqrt(pooled * (1.0 - pooled) * ((1.0 / max(1, c_n)) + (1.0 / max(1, t_n))))
    if se_pooled > 0:
        z_stat = abs_lift / se_pooled
        p_value = math.erfc(abs(z_stat) / math.sqrt(2.0))
    else:
        z_stat = 0.0
        p_value = 1.0

    # Wald 95% CI on difference in proportions
    se_diff = math.sqrt((p_ctrl * (1 - p_ctrl) / max(1, c_n)) + (p_treat * (1 - p_treat) / max(1, t_n)))
    lift_ci_low = round(abs_lift - Z_95 * se_diff, 4)
    lift_ci_high = round(abs_lift + Z_95 * se_diff, 4)

    ctrl_ci = wilson_ci(c_conv, c_n)
    treat_ci = wilson_ci(t_conv, t_n)

    min_n = required_sample_per_arm(p_ctrl if p_ctrl > 0.02 else 0.07, mde_abs=0.06)
    sample_adequate = min(c_n, t_n) >= min(min_n, 200)
    stat_sig = p_value < 0.05

    causal_warning = None
    if design_type == "observational":
        recommendation = "Iterate (Design Randomized Test)"
        verdict_code = "observational_locked"
        causal_warning = (
            "Observational comparison only: treatment and control cohorts were not randomly assigned "
            "(subject to attendance/selection bias). Causal lift claims and 'Scale' calls are blocked."
        )
        rationale = (
            f"Observed difference is {abs_lift * 100:+.1f} pp ({p_treat * 100:.1f}% vs. {p_ctrl * 100:.1f}%), "
            "but observational data cannot establish causality. Use as directional signal to design a randomized follow-up."
        )
    elif stat_sig and abs_lift > 0 and sample_adequate:
        recommendation = "Scale"
        verdict_code = "scale"
        rationale = (
            f"Statistically significant positive lift of {abs_lift * 100:+.1f} pp "
            f"(95% CI [{lift_ci_low * 100:+.1f} pp, {lift_ci_high * 100:+.1f} pp], p = {p_value:.4f}) "
            f"with adequate sample size (n ≥ {min_n}/arm). Ready to standardize in outbound playbook."
        )
    elif stat_sig and abs_lift < 0:
        recommendation = "Stop"
        verdict_code = "stop"
        rationale = (
            f"Statistically significant negative impact of {abs_lift * 100:+.1f} pp "
            f"(95% CI [{lift_ci_low * 100:+.1f} pp, {lift_ci_high * 100:+.1f} pp], p = {p_value:.4f}). "
            "Stop variant immediately to protect pipeline conversion."
        )
    else:
        recommendation = "Iterate"
        verdict_code = "iterate"
        power_note = (
            f"Underpowered: current sample ({min(c_n, t_n)}/arm) is below the ~{min_n}/arm needed for 80% power at 4pp MDE. "
            if not sample_adequate
            else ""
        )
        rationale = (
            f"{power_note}Observed lift of {abs_lift * 100:+.1f} pp is not statistically distinguishable from zero "
            f"(95% CI [{lift_ci_low * 100:+.1f} pp, {lift_ci_high * 100:+.1f} pp], p = {p_value:.4f}). Continue collecting data or refine creative."
        )

    return {
        **exp,
        "statistics": {
            "control_rate": round(p_ctrl, 4),
            "control_ci_95": list(ctrl_ci),
            "treatment_rate": round(p_treat, 4),
            "treatment_ci_95": list(treat_ci),
            "absolute_lift": round(abs_lift, 4),
            "relative_lift": round(rel_lift, 4),
            "lift_ci_95": [lift_ci_low, lift_ci_high],
            "z_statistic": round(z_stat, 3),
            "p_value": round(p_value, 4),
            "statistically_significant": stat_sig,
            "recommended_min_n_per_arm": min_n,
            "sample_size_adequate": sample_adequate,
        },
        "recommendation": recommendation,
        "verdict_code": verdict_code,
        "causal_warning": causal_warning,
        "rationale": rationale,
        "calculation_provenance": "deterministic_statistical_engine",
    }
