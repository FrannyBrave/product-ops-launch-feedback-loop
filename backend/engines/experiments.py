"""Deterministic growth experimentation statistical engine with causal guardrails.

Methodology (Stage 6 corrected):
- Per-arm uncertainty: Wilson score 95% interval for each arm's conversion rate.
- Treatment-minus-control uncertainty: Newcombe hybrid score 95% interval (method 10),
  built from the two Wilson intervals. Always bounded to [-1, 1].
- Hypothesis test: two-sided pooled two-proportion z-test. When any expected cell
  count is below 5 the normal approximation is unreliable, so the decision uses a
  two-sided Fisher exact test instead.
- Power: one planning assumption for every experiment — 6 pp absolute minimum
  detectable effect (MDE), alpha = 0.05 two-sided, 80% power. No artificial caps.
- "Scale" requires: randomized design, Completed status, significant positive lift,
  AND per-arm sample >= the planned sample size. Significant-but-underpowered
  results are reported as significant but routed to replication ("Iterate").
- Unknown / unsupported / observational designs fail closed (no causal verdicts).
- Running experiments receive no Scale/Stop verdict (fixed-horizon design; interim
  peeking inflates false positives).

Known limitations (documented, not corrected for): no multiple-comparison adjustment
across the experiment registry, sample-ratio-mismatch check assumes a planned 1:1
allocation, and no sequential-testing (alpha-spending) correction.
"""

from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any

ALPHA = 0.05
POWER = 0.80
PLANNING_MDE_ABS = 0.06  # 6 percentage points absolute — single planning MDE used everywhere
Z_95 = NormalDist().inv_cdf(1 - ALPHA / 2)  # 1.959963984540054
SMALL_SAMPLE_MIN_EXPECTED = 5.0
SRM_ALPHA = 0.001

DESIGN_ALIASES: dict[str, str] = {
    "randomized": "randomized",
    "randomised": "randomized",
    "randomized_controlled": "randomized",
    "rct": "randomized",
    "observational": "observational",
}
COMPLETED_STATUSES = {"completed"}

CI_METHODS = {
    "per_arm": "Wilson score 95% CI for each arm's own conversion rate (not a test of the difference).",
    "difference": "Newcombe hybrid score 95% CI for treatment minus control (the uncertainty in the lift).",
}


def _to_count(value: Any, field: str) -> int:
    """Parse a count strictly: integers only (no silent truncation of 1.7 -> 1)."""
    if isinstance(value, bool):
        raise ValueError(f"{field} must be an integer count.")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError(f"{field} must be a whole-number count.")
        return int(value)
    text = str(value).strip()
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(f"{field} must be a whole-number count.") from exc


def normalize_design(raw: Any) -> str:
    key = str(raw if raw is not None else "").strip().lower().replace("-", "_").replace(" ", "_")
    return DESIGN_ALIASES.get(key, "unsupported")


def _wilson_raw(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    margin = (z / denom) * math.sqrt((p * (1.0 - p) / total) + (z * z) / (4.0 * total * total))
    return (max(0.0, center - margin), min(1.0, center + margin))


def wilson_ci(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    lo, hi = _wilson_raw(successes, total, z)
    return (round(lo, 4), round(hi, 4))


def newcombe_diff_ci(c_conv: int, c_n: int, t_conv: int, t_n: int, z: float = Z_95) -> tuple[float, float]:
    """Newcombe (1998) method 10 hybrid score interval for p_treatment - p_control."""
    p_c = c_conv / c_n
    p_t = t_conv / t_n
    l_c, u_c = _wilson_raw(c_conv, c_n, z)
    l_t, u_t = _wilson_raw(t_conv, t_n, z)
    d = p_t - p_c
    lower = d - math.sqrt((p_t - l_t) ** 2 + (u_c - p_c) ** 2)
    upper = d + math.sqrt((u_t - p_t) ** 2 + (p_c - l_c) ** 2)
    return (round(max(-1.0, lower), 4), round(min(1.0, upper), 4))


def fisher_exact_two_sided(c_conv: int, c_n: int, t_conv: int, t_n: int) -> float:
    """Two-sided Fisher exact p-value (sum of tables no more probable than observed)."""
    total = c_n + t_n
    k = c_conv + t_conv
    denom = math.comb(total, t_n)

    def pmf(x: int) -> float:
        return math.comb(k, x) * math.comb(total - k, t_n - x) / denom

    observed = pmf(t_conv)
    lo, hi = max(0, k - c_n), min(k, t_n)
    p = sum(pr for pr in (pmf(x) for x in range(lo, hi + 1)) if pr <= observed * (1 + 1e-7))
    return min(1.0, p)


def required_sample_per_arm(
    baseline_rate: float,
    mde_abs: float = PLANNING_MDE_ABS,
    alpha: float = ALPHA,
    power: float = POWER,
) -> int:
    """Normal-approximation per-arm sample size for a two-sided two-proportion test."""
    z_alpha = NormalDist().inv_cdf(1 - alpha / 2)
    z_beta = NormalDist().inv_cdf(power)
    p1 = min(0.95, max(0.01, baseline_rate))
    p2 = min(0.99, p1 + mde_abs)
    p_bar = (p1 + p2) / 2.0
    num = (z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return int(math.ceil(num / max(1e-12, (p2 - p1) ** 2)))


def sample_ratio_check(c_n: int, t_n: int) -> float:
    """Chi-square (1 df) p-value against a planned 1:1 allocation."""
    chi2 = (c_n - t_n) ** 2 / (c_n + t_n)
    return math.erfc(math.sqrt(chi2 / 2.0))


def analyze_experiment(exp: dict[str, Any]) -> dict[str, Any]:
    c_n = _to_count(exp.get("control_n"), "control_n")
    c_conv = _to_count(exp.get("control_conv"), "control_conv")
    t_n = _to_count(exp.get("treatment_n"), "treatment_n")
    t_conv = _to_count(exp.get("treatment_conv"), "treatment_conv")
    if c_n <= 0 or t_n <= 0:
        raise ValueError("control_n and treatment_n must be positive integers.")
    if c_conv < 0 or t_conv < 0 or c_conv > c_n or t_conv > t_n:
        raise ValueError("Conversion counts must satisfy 0 <= conversions <= sample size.")

    design = normalize_design(exp.get("design_type", ""))
    status = str(exp.get("status") or "").strip().lower()
    is_completed = status in COMPLETED_STATUSES

    p_ctrl = c_conv / c_n
    p_treat = t_conv / t_n
    abs_lift = p_treat - p_ctrl
    rel_lift = (abs_lift / p_ctrl) if p_ctrl > 0 else None  # undefined when control rate is zero

    pooled = (c_conv + t_conv) / (c_n + t_n)
    se_pooled = math.sqrt(pooled * (1.0 - pooled) * (1.0 / c_n + 1.0 / t_n))
    if se_pooled > 0:
        z_stat = abs_lift / se_pooled
        z_p_value = math.erfc(abs(z_stat) / math.sqrt(2.0))
    else:
        z_stat, z_p_value = 0.0, 1.0

    min_expected = min(c_n * pooled, c_n * (1 - pooled), t_n * pooled, t_n * (1 - pooled))
    small_sample = min_expected < SMALL_SAMPLE_MIN_EXPECTED
    if small_sample:
        p_value = fisher_exact_two_sided(c_conv, c_n, t_conv, t_n)
        test_method = "Two-sided Fisher exact test (expected cell count < 5; normal approximation unreliable)"
    else:
        p_value = z_p_value
        test_method = "Two-sided pooled two-proportion z-test"

    lift_ci = newcombe_diff_ci(c_conv, c_n, t_conv, t_n)
    ctrl_ci = wilson_ci(c_conv, c_n)
    treat_ci = wilson_ci(t_conv, t_n)

    min_n = required_sample_per_arm(p_ctrl)
    smaller_arm = min(c_n, t_n)
    sample_adequate = smaller_arm >= min_n
    stat_sig = p_value < ALPHA
    srm_p = sample_ratio_check(c_n, t_n) if design == "randomized" else None
    srm_flag = srm_p is not None and srm_p < SRM_ALPHA

    ci_txt = f"95% CI for the difference [{lift_ci[0] * 100:+.1f} pp, {lift_ci[1] * 100:+.1f} pp]"
    obs_txt = f"{abs_lift * 100:+.1f} pp ({p_treat * 100:.1f}% vs. {p_ctrl * 100:.1f}%)"
    power_txt = f"planned {min_n}/arm for 80% power at a {PLANNING_MDE_ABS * 100:.0f} pp MDE"

    causal_warning = None
    reason_code = None
    if design == "observational":
        recommendation, verdict_code, reason_code = "Iterate (Design Randomized Test)", "observational_locked", "observational_design"
        causal_warning = (
            "Observational comparison only: treatment and control cohorts were not randomly assigned "
            "(subject to attendance/selection bias). Causal lift claims and 'Scale' calls are blocked."
        )
        rationale = (
            f"Observed difference is {obs_txt}, but observational data cannot establish causality. "
            "Use as a directional signal to design a randomized follow-up."
        )
    elif design == "unsupported":
        recommendation, verdict_code, reason_code = "Hold (Unsupported Design — Review Required)", "design_locked", "unsupported_design"
        causal_warning = (
            f"Design type '{exp.get('design_type')}' is not a supported randomized design. "
            "Failing closed: no causal or Scale/Stop verdict is issued."
        )
        rationale = f"Observed difference is {obs_txt}. Classify the design as randomized or observational before interpreting it."
    elif not is_completed:
        recommendation, verdict_code, reason_code = "Monitor (Running — No Interim Verdict)", "in_progress", "not_completed"
        rationale = (
            f"Experiment status is '{exp.get('status')}'. Interim result {obs_txt}, {ci_txt}, p = {p_value:.4f}. "
            f"This is a fixed-horizon test: no Scale/Stop verdict until it completes ({power_txt}). "
            "Repeated interim looks inflate false-positive rates."
        )
    elif srm_flag:
        recommendation, verdict_code, reason_code = "Investigate (Sample Ratio Mismatch)", "iterate", "sample_ratio_mismatch"
        rationale = (
            f"Arm sizes {c_n} vs. {t_n} deviate from the planned 1:1 allocation (SRM p = {srm_p:.5f}). "
            "Assignment may be broken; do not interpret the lift until randomization is audited."
        )
    elif stat_sig and abs_lift > 0 and sample_adequate:
        recommendation, verdict_code, reason_code = "Scale", "scale", "significant_adequately_powered"
        rationale = (
            f"Statistically significant positive lift of {obs_txt}, {ci_txt}, p = {p_value:.4f}, "
            f"with {smaller_arm}/arm meeting the {power_txt}."
        )
    elif stat_sig and abs_lift > 0:
        recommendation, verdict_code, reason_code = "Iterate (Significant but Underpowered — Replicate)", "iterate", "significant_underpowered"
        rationale = (
            f"Statistically significant at alpha = 0.05 (p = {p_value:.4f}): lift {obs_txt}, {ci_txt}. "
            f"However the smaller arm ({smaller_arm}) is below the {power_txt}, so the effect estimate is imprecise "
            "and likely overstated. Replicate or extend the test before standardizing."
        )
    elif stat_sig and abs_lift < 0:
        recommendation, verdict_code, reason_code = "Stop", "stop", "significant_negative"
        underpower_note = "" if sample_adequate else f" (sample {smaller_arm}/arm is below the {power_txt}; harm signal is still sufficient to stop)"
        rationale = (
            f"Statistically significant negative impact of {obs_txt}, {ci_txt}, p = {p_value:.4f}{underpower_note}. "
            "Stop the variant to protect pipeline conversion."
        )
    else:
        recommendation, verdict_code = "Iterate", "iterate"
        reason_code = "not_significant_underpowered" if not sample_adequate else "not_significant"
        power_note = f"Underpowered: smaller arm ({smaller_arm}) is below the {power_txt}. " if not sample_adequate else ""
        rationale = (
            f"{power_note}Observed lift of {obs_txt} is not statistically significant at alpha = 0.05 "
            f"({ci_txt}, p = {p_value:.4f}). Continue collecting data or refine the treatment."
        )

    return {
        **exp,
        "design_type_normalized": design,
        "statistics": {
            "control_rate": round(p_ctrl, 4),
            "control_ci_95": list(ctrl_ci),
            "treatment_rate": round(p_treat, 4),
            "treatment_ci_95": list(treat_ci),
            "absolute_lift": round(abs_lift, 4),
            "relative_lift": round(rel_lift, 4) if rel_lift is not None else None,
            "lift_ci_95": list(lift_ci),
            "z_statistic": round(z_stat, 3),
            "z_test_p_value": round(z_p_value, 4),
            "p_value": round(p_value, 4),
            "test_method": test_method,
            "small_sample": small_sample,
            "min_expected_cell_count": round(min_expected, 2),
            "statistically_significant": stat_sig,
            "planning_mde_abs": PLANNING_MDE_ABS,
            "recommended_min_n_per_arm": min_n,
            "sample_size_adequate": sample_adequate,
            "srm_p_value": round(srm_p, 5) if srm_p is not None else None,
            "ci_methods": CI_METHODS,
        },
        "recommendation": recommendation,
        "verdict_code": verdict_code,
        "verdict_reason_code": reason_code,
        "causal_warning": causal_warning,
        "rationale": rationale,
        "calculation_provenance": "deterministic_statistical_engine",
    }
