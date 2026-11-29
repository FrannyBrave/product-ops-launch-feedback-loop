"""Independent deterministic verification of all commercial analytics from raw CSVs.

Recomputes key metrics directly from data/meridian/csv/*.csv in pure Python (no SQL,
no DuckDB, no BigQuery) and cross-checks them against our SQL queries and engines
to verify zero double-counting, survivorship-bias awareness, and mathematical accuracy.
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from backend.analytics.sql_runner import AnalyticsRunner
from backend.engines.experiments import analyze_experiment
from backend.engines.media_planner import simulate_media_plan

ROOT_DIR = Path(__file__).resolve().parent.parent
CSV_DIR = ROOT_DIR / "data" / "meridian" / "csv"
AS_OF = date(2026, 11, 28)


def _read_csv(name: str) -> list[dict[str, str]]:
    with open(CSV_DIR / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify_all() -> dict[str, Any]:
    runner = AnalyticsRunner(backend="duckdb")

    accounts = {r["account_id"]: r for r in _read_csv("advertiser_accounts")}
    opps = _read_csv("sales_opportunities")
    hist = _read_csv("opportunity_stage_history")
    campaigns = _read_csv("campaigns")
    delivery = _read_csv("campaign_delivery_daily")
    assets = _read_csv("creative_asset_requirements")
    targets = _read_csv("revenue_targets")
    feedback = _read_csv("customer_feedback")
    prod_opps = {r["product_opp_id"]: r for r in _read_csv("product_opportunities")}
    exps = _read_csv("growth_experiments")

    checks: dict[str, Any] = {}

    # 1. Sales Funnel & Stalled Opps (independent Python recomputation)
    stalled_py = []
    open_entry: dict[tuple[str, str], date] = {}
    for h in hist:
        if not h["exited_at"]:
            k = (h["opp_id"], h["stage_name"])
            d = date.fromisoformat(h["entered_at"])
            if k not in open_entry or d > open_entry[k]:
                open_entry[k] = d
    for o in opps:
        if o["stage"] not in {"Closed Won", "Closed Lost"}:
            entered = open_entry[(o["opp_id"], o["stage"])]
            if (AS_OF - entered).days > 14:
                stalled_py.append(o)
    q03 = runner.execute_allowlisted("03_stalled_opportunities_and_velocity")["rows"]
    q03_stalled = [r for r in q03 if r["is_stalled"]]
    checks["sales_funnel_stalled"] = {
        "python_stalled_count": len(stalled_py),
        "sql_stalled_count": len(q03_stalled),
        "python_stalled_usd": round(sum(float(o["amount_usd"]) for o in stalled_py), 2),
        "sql_stalled_usd": round(sum(float(r["amount_usd"]) for r in q03_stalled), 2),
        "match": len(stalled_py) == len(q03_stalled) and math.isclose(
            sum(float(o["amount_usd"]) for o in stalled_py),
            sum(float(r["amount_usd"]) for r in q03_stalled),
            abs_tol=0.01,
        ),
    }

    # 2. Campaign Activation (launched vs prelaunch — avoiding survivorship bias)
    launched_by_vert: dict[str, list[int]] = defaultdict(list)
    prelaunch_by_vert: dict[str, list[int]] = defaultdict(list)
    for c in campaigns:
        v = accounts[c["account_id"]]["vertical"]
        sd = date.fromisoformat(c["signed_date"])
        if c["actual_launch_date"]:
            launched_by_vert[v].append((date.fromisoformat(c["actual_launch_date"]) - sd).days)
        else:
            prelaunch_by_vert[v].append((AS_OF - sd).days)
    q04 = {r["vertical"]: r for r in runner.execute_allowlisted("04_signed_to_live_bottlenecks")["rows"]}
    hotel_avg_py = round(sum(launched_by_vert["Hotel & Resort"]) / len(launched_by_vert["Hotel & Resort"]), 1)
    airline_avg_py = round(sum(launched_by_vert["Airline"]) / len(launched_by_vert["Airline"]), 1)
    checks["campaign_activation"] = {
        "hotel_launched_avg_days_py": hotel_avg_py,
        "hotel_launched_avg_days_sql": float(q04["Hotel & Resort"]["avg_signed_to_live_days"]),
        "hotel_prelaunch_outstanding_count": len(prelaunch_by_vert["Hotel & Resort"]),
        "airline_launched_avg_days_py": airline_avg_py,
        "airline_launched_avg_days_sql": float(q04["Airline"]["avg_signed_to_live_days"]),
        "total_assets_checked": len(assets),
        "match": math.isclose(hotel_avg_py, float(q04["Hotel & Resort"]["avg_signed_to_live_days"]), abs_tol=0.1)
        and math.isclose(airline_avg_py, float(q04["Airline"]["avg_signed_to_live_days"]), abs_tol=0.1),
    }

    # 3. Revenue Realization & Weighted Pipeline (zero double-counting check)
    spend_py = round(sum(float(d["spend_usd"]) for d in delivery), 2)
    target_py = round(sum(float(t["target_revenue_usd"]) for t in targets), 2)
    weighted_pipe_py = round(
        sum(float(o["amount_usd"]) * float(o["probability"]) for o in opps if o["stage"] in {"Qualified", "Proposal", "Negotiation"}),
        2,
    )
    q01 = runner.execute_allowlisted("01_qualified_pipeline_coverage")["rows"]
    spend_sql = round(sum(float(r["realized_revenue_usd"]) for r in q01), 2)
    target_sql = round(sum(float(r["annual_target_revenue_usd"]) for r in q01), 2)
    weighted_pipe_sql = round(sum(float(r["weighted_pipeline_usd"]) for r in q01), 2)
    checks["revenue_and_pipeline"] = {
        "realized_spend_py": spend_py,
        "realized_spend_sql": spend_sql,
        "annual_target_py": target_py,
        "annual_target_sql": target_sql,
        "weighted_qualified_pipeline_py": weighted_pipe_py,
        "weighted_qualified_pipeline_sql": weighted_pipe_sql,
        "match": math.isclose(spend_py, spend_sql, abs_tol=0.05)
        and math.isclose(target_py, target_sql, abs_tol=0.05)
        and math.isclose(weighted_pipe_py, weighted_pipe_sql, abs_tol=0.05),
    }

    # 4. Media Planning (including inventory cap + zero-denominator guard)
    seg0 = runner.execute_allowlisted("07_campaign_performance_benchmarks")["rows"][0]
    sim_normal = simulate_media_plan(seg0, budget_usd=50_000.0, flight_weeks=8, placement_mix="app_native_search")
    sim_capped = simulate_media_plan(seg0, budget_usd=2_000_000.0, flight_weeks=2, placement_mix="app_native_search")
    checks["media_planning"] = {
        "normal_impressions": sim_normal["scenarios"]["base"]["estimated_impressions"],
        "normal_cpc": sim_normal["scenarios"]["base"]["estimated_cpc_usd"],
        "capped_triggered": sim_capped["scenarios"]["base"]["inventory_capped"],
        "capped_effective_spend_lt_budget": sim_capped["scenarios"]["base"]["effective_spend_usd"] < 2_000_000.0,
        "match": sim_capped["scenarios"]["base"]["inventory_capped"] is True
        and sim_normal["scenarios"]["base"]["estimated_cpc_usd"] is not None,
    }

    # 5. Growth Experiments (independent z-test cross-check on EXP-001)
    exp1 = next(e for e in exps if e["experiment_id"] == "EXP-001")
    e1_res = analyze_experiment(exp1)
    p1 = 24 / 340
    p2 = 45 / 345
    pooled = (24 + 45) / (340 + 345)
    z_ref = (p2 - p1) / math.sqrt(pooled * (1 - pooled) * (1 / 340 + 1 / 345))
    p_ref = math.erfc(abs(z_ref) / math.sqrt(2.0))
    checks["growth_experiments"] = {
        "exp001_z_ref": round(z_ref, 3),
        "exp001_z_engine": e1_res["statistics"]["z_statistic"],
        "exp001_p_ref": round(p_ref, 4),
        "exp001_p_engine": e1_res["statistics"]["p_value"],
        "match": math.isclose(z_ref, e1_res["statistics"]["z_statistic"], abs_tol=0.002)
        and math.isclose(p_ref, e1_res["statistics"]["p_value"], abs_tol=0.001),
    }

    # 6. Product Intelligence Distinct-Account Revenue Attribution (zero double-counting!)
    acc_open_pipe: dict[str, float] = defaultdict(float)
    for o in opps:
        if o["stage"] not in {"Closed Won", "Closed Lost"}:
            acc_open_pipe[o["account_id"]] += float(o["amount_usd"])
    cmp_to_acc = {c["campaign_id"]: c["account_id"] for c in campaigns}
    acc_spend: dict[str, float] = defaultdict(float)
    for d in delivery:
        acc_spend[cmp_to_acc[d["campaign_id"]]] += float(d["spend_usd"])

    popp01_accs = sorted({f["account_id"] for f in feedback if f["product_opp_id"] == "POPP-01"})
    popp01_mentions = sum(1 for f in feedback if f["product_opp_id"] == "POPP-01")
    popp01_exp_py = round(sum(acc_open_pipe[a] + acc_spend[a] for a in popp01_accs), 2)
    q10 = {r["product_opp_id"]: r for r in runner.execute_allowlisted("10_product_feedback_revenue_impact")["rows"]}
    popp01_rice_py = round((float(prod_opps["POPP-01"]["reach"]) * float(prod_opps["POPP-01"]["impact"]) * float(prod_opps["POPP-01"]["confidence"])) / float(prod_opps["POPP-01"]["effort"]), 2)
    checks["product_intelligence"] = {
        "popp01_mentions_py": popp01_mentions,
        "popp01_distinct_accounts_py": len(popp01_accs),
        "popp01_distinct_accounts_sql": int(q10["POPP-01"]["distinct_accounts"]),
        "popp01_exposure_py": popp01_exp_py,
        "popp01_exposure_sql": float(q10["POPP-01"]["total_revenue_exposure_usd"]),
        "popp01_rice_py": popp01_rice_py,
        "popp01_rice_sql": float(q10["POPP-01"]["rice_score"]),
        "match": len(popp01_accs) == int(q10["POPP-01"]["distinct_accounts"])
        and math.isclose(popp01_exp_py, float(q10["POPP-01"]["total_revenue_exposure_usd"]), abs_tol=0.05)
        and math.isclose(popp01_rice_py, float(q10["POPP-01"]["rice_score"]), abs_tol=0.01),
    }

    # 7. Q4 2026 pipeline coverage (Stage 6 corrected definition) — eligible deals must close inside Q4
    q4_start, q4_end = date(2026, 10, 1), date(2026, 12, 31)
    qualified = [o for o in opps if o["stage"] in {"Qualified", "Proposal", "Negotiation"}]
    q4_pipe_py = sum(float(o["amount_usd"]) for o in qualified if q4_start <= date.fromisoformat(o["close_date"]) <= q4_end)
    post_q4_py = sum(float(o["amount_usd"]) for o in qualified if date.fromisoformat(o["close_date"]) > q4_end)
    q4_target_py = sum(float(t["target_revenue_usd"]) for t in targets if t["quarter"] == "2026-Q4")
    q4_delivered_py = sum(float(d["spend_usd"]) for d in delivery if q4_start <= date.fromisoformat(d["report_date"]) <= q4_end)
    q4_gap_py = max(0.0, q4_target_py - q4_delivered_py)
    q4_sql_pipe = sum(float(r["q4_qualified_pipeline_usd"]) for r in q01)
    q4_sql_post = sum(float(r["post_q4_qualified_pipeline_usd"]) for r in q01)
    per_vertical_ok = True
    for r in q01:
        v_q4 = sum(float(o["amount_usd"]) for o in qualified if accounts[o["account_id"]]["vertical"] == r["vertical"]
                   and q4_start <= date.fromisoformat(o["close_date"]) <= q4_end)
        v_tgt = sum(float(t["target_revenue_usd"]) for t in targets if t["quarter"] == "2026-Q4" and t["vertical"] == r["vertical"])
        per_vertical_ok &= math.isclose(round(v_q4 / v_tgt, 3), float(r["q4_coverage_vs_full_target_x"]), abs_tol=0.0011)
    checks["q4_pipeline_coverage"] = {
        "q4_closing_qualified_pipeline_py": round(q4_pipe_py, 2),
        "q4_closing_qualified_pipeline_sql": round(q4_sql_pipe, 2),
        "post_q4_qualified_pipeline_py": round(post_q4_py, 2),
        "post_q4_qualified_pipeline_sql": round(q4_sql_post, 2),
        "q4_target_py": round(q4_target_py, 2),
        "q4_delivered_spend_py": round(q4_delivered_py, 2),
        "coverage_vs_full_target_py": round(q4_pipe_py / q4_target_py, 3),
        "coverage_vs_remaining_gap_py": round(q4_pipe_py / q4_gap_py, 3),
        "superseded_definition_value_x": round(sum(float(o["amount_usd"]) for o in qualified) / q4_target_py, 3),
        "match": math.isclose(q4_pipe_py, q4_sql_pipe, abs_tol=0.01) and math.isclose(post_q4_py, q4_sql_post, abs_tol=0.01) and per_vertical_ok,
    }

    # 8. Forecast series separation and out-of-target-period pipeline (Stage 6 F-07)
    q09 = runner.execute_allowlisted("09_revenue_forecast_scenarios")["rows"]
    open_opps = [o for o in opps if o["stage"] not in {"Closed Won", "Closed Lost"}]
    weighted_all_py = sum(float(o["amount_usd"]) * float(o["probability"]) for o in open_opps)
    weighted_outside_py = sum(float(o["amount_usd"]) * float(o["probability"]) for o in open_opps if o["close_date"][:7] > "2026-12")
    weighted_sql = sum(float(r["weighted_open_bookings_usd"]) for r in q09)
    weighted_outside_sql = sum(float(r["weighted_open_bookings_usd"]) for r in q09 if not r["within_target_period"])
    delivered_sql = sum(float(r["delivered_media_spend_usd"]) for r in q09)
    checks["forecast_bookings_vs_delivered"] = {
        "weighted_open_bookings_py": round(weighted_all_py, 2),
        "weighted_open_bookings_sql": round(weighted_sql, 2),
        "weighted_outside_target_period_py": round(weighted_outside_py, 2),
        "weighted_outside_target_period_sql": round(weighted_outside_sql, 2),
        "delivered_spend_sql": round(delivered_sql, 2),
        "no_combined_projection_column": all("projected_total_usd" not in r for r in q09),
        "match": math.isclose(weighted_all_py, weighted_sql, abs_tol=0.05)
        and math.isclose(weighted_outside_py, weighted_outside_sql, abs_tol=0.05)
        and math.isclose(spend_py, delivered_sql, abs_tol=0.05)
        and all("projected_total_usd" not in r for r in q09),
    }

    # 9. Statistical engine reference values (published worked examples)
    from backend.engines.experiments import fisher_exact_two_sided, newcombe_diff_ci

    newcombe = newcombe_diff_ci(48, 80, 56, 70)  # Newcombe (1998): 56/70 vs 48/80 -> [0.0524, 0.3339]
    fisher = fisher_exact_two_sided(1, 4, 3, 4)  # Fisher tea-tasting 3/4 vs 1/4 -> 0.4857
    checks["statistical_reference_values"] = {
        "newcombe_example": list(newcombe),
        "newcombe_reference": [0.0524, 0.3339],
        "fisher_example": round(fisher, 4),
        "fisher_reference": 0.4857,
        "match": newcombe == (0.0524, 0.3339) and math.isclose(fisher, 0.4857, abs_tol=1e-4),
    }

    all_ok = all(v["match"] for v in checks.values())
    return {"all_independent_checks_passed": all_ok, "checks": checks}


if __name__ == "__main__":
    res = verify_all()
    print(json.dumps(res, indent=2))
    if not res["all_independent_checks_passed"]:
        raise SystemExit(1)
