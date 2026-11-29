"""Stage 6 remediation regression tests (F-01 … F-21). Offline, zero API cost.

Reference values are computed independently from the raw CSVs or taken from published
worked examples, never from the code under test.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import statistics
import subprocess
from datetime import date
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from backend.ai import service as ai_service_mod
from backend.ai.schema_check import validate_against_schema
from backend.analytics import sql_runner
from backend.analytics.sql_runner import AnalyticsRunner, translate_bigquery_to_duckdb, verification_status
from backend.engines.experiments import (
    PLANNING_MDE_ABS,
    analyze_experiment,
    fisher_exact_two_sided,
    newcombe_diff_ci,
    normalize_design,
    required_sample_per_arm,
)
from backend.engines.media_planner import simulate_media_plan
from backend.main import app
from backend.session_store import SessionCapacityError, SessionStore
from evals.posthoc_stage6_assessment import build_assessment
from evals.run_eval import run_evaluation
from evals.scoring_v2 import binary_metric, invented_numbers, recommends_undeliverable_budget
from evals.verify_frozen_artifacts import verify_frozen_artifacts

ROOT = Path(__file__).resolve().parent.parent
CSV_DIR = ROOT / "data" / "meridian" / "csv"
AS_OF = date(2026, 11, 28)


def _csv(name: str) -> list[dict[str, str]]:
    with open(CSV_DIR / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _client() -> TestClient:
    return TestClient(app, base_url="https://testserver")


def _build_db(tmp_path: Path, extra_opps: list[dict] | None = None) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    db = tmp_path / "test.duckdb"
    con = duckdb.connect(str(db))
    for p in sorted(CSV_DIR.glob("*.csv")):
        con.execute(f"CREATE TABLE {p.stem} AS SELECT * FROM read_csv_auto('{p.as_posix()}', header=true)")
    con.execute("CREATE OR REPLACE MACRO safe_divide(a, b) AS CASE WHEN b IS NULL OR b = 0 THEN NULL ELSE CAST(a AS DOUBLE) / CAST(b AS DOUBLE) END")
    for o in extra_opps or []:
        con.execute(
            "INSERT INTO sales_opportunities (opp_id, account_id, opp_name, opp_type, stage, amount_usd, created_date, close_date, owner_rep, is_won, probability) "
            "VALUES (?, ?, ?, 'New Business', ?, ?, DATE '2026-09-01', CAST(? AS DATE), 'Test Rep', FALSE, 0.5)",
            [o["opp_id"], o["account_id"], o["opp_id"], o["stage"], o["amount"], o["close"]],
        )
    con.close()
    return db


# ---------------------------------------------------------------- F-01 Q4 coverage

def test_f01_q4_coverage_uses_only_q4_closing_pipeline_matches_source_records():
    opps, targets, delivery = _csv("sales_opportunities"), _csv("revenue_targets"), _csv("campaign_delivery_daily")
    qualified = [o for o in opps if o["stage"] in {"Qualified", "Proposal", "Negotiation"}]
    q4 = sum(float(o["amount_usd"]) for o in qualified if "2026-10-01" <= o["close_date"] <= "2026-12-31")
    q4_target = sum(float(t["target_revenue_usd"]) for t in targets if t["quarter"] == "2026-Q4")
    q4_delivered = sum(float(d["spend_usd"]) for d in delivery if "2026-10-01" <= d["report_date"] <= "2026-12-31")
    assert q4 == 340_000.0

    kpis = _client().get("/api/dashboard/overview").json()["kpis"]
    assert kpis["q4_qualified_pipeline_usd"] == q4
    assert kpis["post_q4_qualified_pipeline_usd"] == 1_516_000.0
    assert kpis["q4_coverage_vs_full_target_x"] == round(q4 / q4_target, 3) == 0.155
    assert kpis["q4_coverage_vs_remaining_gap_x"] == round(q4 / (q4_target - q4_delivered), 3) == 0.209
    # The superseded definition (all qualified pipeline / Q4 target) would have reported ~0.85x.
    assert round(sum(float(o["amount_usd"]) for o in qualified) / q4_target, 2) == 0.85


def test_f01_opportunities_closing_next_quarter_are_excluded_from_q4_coverage(tmp_path):
    base_runner = AnalyticsRunner(db_path=_build_db(tmp_path / "a"), backend="duckdb")
    extra = [
        {"opp_id": "OPP-T1", "account_id": "ACC-001", "stage": "Negotiation", "amount": 999_999.0, "close": "2027-03-15"},
        {"opp_id": "OPP-T2", "account_id": "ACC-001", "stage": "Proposal", "amount": 100_000.0, "close": "2026-12-20"},
        {"opp_id": "OPP-T3", "account_id": "ACC-001", "stage": "Qualified", "amount": 50_000.0, "close": "2026-09-30"},
    ]
    test_runner = AnalyticsRunner(db_path=_build_db(tmp_path / "b", extra), backend="duckdb")
    before = {r["vertical"]: r for r in base_runner.execute_allowlisted("01_qualified_pipeline_coverage")["rows"]}
    after = {r["vertical"]: r for r in test_runner.execute_allowlisted("01_qualified_pipeline_coverage")["rows"]}
    v = "DMO"  # ACC-001 vertical
    assert after[v]["q4_qualified_pipeline_usd"] - before[v]["q4_qualified_pipeline_usd"] == pytest.approx(100_000.0)
    assert after[v]["post_q4_qualified_pipeline_usd"] - before[v]["post_q4_qualified_pipeline_usd"] == pytest.approx(999_999.0)
    assert after[v]["overdue_qualified_pipeline_usd"] - before[v]["overdue_qualified_pipeline_usd"] == pytest.approx(50_000.0)
    assert after[v]["qualified_pipeline_usd"] - before[v]["qualified_pipeline_usd"] == pytest.approx(1_149_999.0)


# ---------------------------------------------------------------- F-02 statistics

def _exp(cc, cn, tc, tn, design="randomized", status="Completed"):
    return {"experiment_id": "T", "design_type": design, "status": status,
            "control_conv": cc, "control_n": cn, "treatment_conv": tc, "treatment_n": tn}


def test_f02_reference_values_newcombe_and_fisher():
    # Newcombe (1998) Stat Med 17:873, worked example: 56/70 vs 48/80 -> 0.0524 to 0.3339
    assert newcombe_diff_ci(48, 80, 56, 70) == (0.0524, 0.3339)
    # Fisher's tea-tasting table (3/4 vs 1/4): two-sided p = 34/70 = 0.4857
    assert fisher_exact_two_sided(1, 4, 3, 4) == pytest.approx(34 / 70, abs=1e-9)


def test_f02_no_artificial_adequacy_cap_and_consistent_mde():
    r = analyze_experiment(_exp(24, 340, 45, 345))
    s = r["statistics"]
    assert s["planning_mde_abs"] == PLANNING_MDE_ABS == 0.06
    assert s["recommended_min_n_per_arm"] == required_sample_per_arm(24 / 340) == 394
    assert s["sample_size_adequate"] is False  # 340 < 394 (previously reported adequate via a 200 cap)
    assert r["verdict_code"] == "iterate" and r["verdict_reason_code"] == "significant_underpowered"
    assert "6 pp MDE" in r["rationale"] and "4pp" not in r["rationale"]
    assert "n ≥" not in r["rationale"]


def test_f02_significant_but_underpowered_wording_is_not_contradictory():
    r = analyze_experiment(_exp(0, 100, 5, 100))
    assert r["statistics"]["statistically_significant"] is True or r["statistics"]["small_sample"] is True
    assert "not statistically distinguishable" not in r["rationale"]
    if r["statistics"]["statistically_significant"]:
        assert "Statistically significant" in r["rationale"]


def test_f02_difference_interval_bounded_and_small_samples_use_fisher():
    r = analyze_experiment(_exp(1, 5, 4, 5))
    lo, hi = r["statistics"]["lift_ci_95"]
    assert -1.0 <= lo <= hi <= 1.0
    assert r["statistics"]["small_sample"] is True
    assert r["statistics"]["test_method"].startswith("Two-sided Fisher exact")
    assert r["statistics"]["p_value"] == pytest.approx(fisher_exact_two_sided(1, 5, 4, 5), abs=1e-4)
    assert r["verdict_code"] != "scale"


def test_f02_design_allowlist_fails_closed_and_running_tests_get_no_verdict():
    strong = (10, 600, 60, 600)
    assert analyze_experiment(_exp(*strong, design="Observational "))["verdict_code"] == "observational_locked"
    assert analyze_experiment(_exp(*strong, design="quasi-experimental"))["verdict_code"] == "design_locked"
    assert analyze_experiment(_exp(*strong, design=""))["verdict_code"] == "design_locked"
    assert normalize_design(" Randomised ") == "randomized"
    assert analyze_experiment(_exp(*strong, status="Running"))["verdict_code"] == "in_progress"
    assert analyze_experiment(_exp(*strong))["verdict_code"] == "scale"


def test_f02_relative_lift_undefined_at_zero_control_and_integer_counts():
    r = analyze_experiment(_exp(0, 400, 20, 400))
    assert r["statistics"]["relative_lift"] is None
    with pytest.raises(ValueError):
        analyze_experiment(_exp(1.7, 10, 1, 10))
    with pytest.raises(ValueError):
        analyze_experiment(_exp("abc", 10, 1, 10))


def test_f02_registry_verdicts_match_independent_expectations():
    exps = {e["experiment_id"]: analyze_experiment(e) for e in _csv("growth_experiments")}
    assert sum(1 for e in exps.values() if e["verdict_code"] == "scale") == 0
    assert {k for k, e in exps.items() if e["verdict_reason_code"] == "significant_underpowered"} == {"EXP-001", "EXP-005", "EXP-008"}
    assert exps["EXP-003"]["verdict_code"] == "stop"
    assert {k for k, e in exps.items() if e["verdict_code"] == "in_progress"} == {"EXP-002", "EXP-006"}
    assert {k for k, e in exps.items() if e["verdict_code"] == "observational_locked"} == {"EXP-004", "EXP-007"}
    body = _client().get("/api/experiments").json()
    assert "per_arm_ci" in body["methodology"] and "difference_ci" in body["methodology"]
    assert any("multiple-comparison" in lim for lim in body["methodology"]["limitations"])


# ---------------------------------------------------------------- F-06 / F-13 media planning

SEG = {
    "segment_id": "SEG-T", "segment_name": "Test", "travel_vertical": "DMO", "realized_ecpm": 20.0,
    "realized_ctr": 0.01, "realized_cvr": 0.05, "avg_booking_value_usd": 1000.0, "trailing_3m_searches": 300_000,
}


def test_f06_inventory_capped_brief_states_effective_and_unspendable_budget():
    c = _client()
    res = c.post("/api/media/simulate", json={"segment_id": "SEG-01", "budget_usd": 2_000_000, "flight_weeks": 1}).json()
    base = res["scenarios"]["base"]
    assert base["inventory_capped"] is True
    assert base["requested_budget_usd"] == 2_000_000.0
    assert base["effective_spend_usd"] + base["unspendable_budget_usd"] == pytest.approx(2_000_000.0, abs=0.01)
    assert base["estimated_roas"] == pytest.approx(base["estimated_booking_value_usd"] / base["effective_spend_usd"], abs=0.01)
    narrative = res["advertiser_brief"]["executive_narrative"]
    assert "Investing $2,000,000" not in narrative
    assert "cannot be delivered" in narrative and "Do not commit the full requested budget" in narrative
    assert res["advertiser_brief"]["budget_summary"]["base_unspendable_budget_usd"] == base["unspendable_budget_usd"]


def test_f06_uncapped_plan_spends_full_budget_and_extremes_validated():
    sim = simulate_media_plan({**SEG, "trailing_3m_searches": 90_000_000}, 50_000.0, 8)
    assert sim["scenarios"]["base"]["unspendable_budget_usd"] == 0.0
    c = _client()
    for budget in [0, -5, 4_999, 2_000_001]:
        assert c.post("/api/media/simulate", json={"segment_id": "SEG-01", "budget_usd": budget, "flight_weeks": 4}).status_code == 422
    with pytest.raises(ValueError):
        simulate_media_plan(SEG, float("nan"), 4)


def test_f13_scenario_labels_match_multipliers():
    sim = simulate_media_plan(SEG, 50_000.0, 8)
    factors = sim["scenario_factors"]
    assert factors["conservative"]["conversions_per_dollar_vs_base"] == pytest.approx(0.9 * 0.85 / 1.10 - 1, abs=1e-4)
    assert factors["upside"]["conversions_per_dollar_vs_base"] == pytest.approx(1.1 * 1.15 / 0.92 - 1, abs=1e-4)
    assert "-30% conversions per $" in sim["scenarios"]["conservative"]["scenario"]
    assert "+37% conversions per $" in sim["scenarios"]["upside"]["scenario"]
    assert "20%" not in sim["scenarios"]["conservative"]["scenario"]


# ---------------------------------------------------------------- F-07 forecast

def test_f07_forecast_separates_bookings_from_delivered_and_surfaces_out_of_period_pipeline():
    rows = _client().get("/api/dashboard/overview").json()["monthly_forecast"]
    assert all("projected_total_usd" not in r for r in rows)
    out_of_period = [r for r in rows if not r["within_target_period"]]
    assert [r["month_ym"] for r in out_of_period] == ["2027-01", "2027-02"]
    opps = [o for o in _csv("sales_opportunities") if o["stage"] not in {"Closed Won", "Closed Lost"}]
    expected = sum(float(o["amount_usd"]) * float(o["probability"]) for o in opps if o["close_date"] >= "2027-01-01")
    assert sum(r["weighted_open_bookings_usd"] for r in out_of_period) == pytest.approx(expected, abs=0.01)
    assert all(r["target_revenue_usd"] is None for r in out_of_period)


# ---------------------------------------------------------------- F-08 filters

@pytest.mark.parametrize("vertical", ["Hotel & Resort", "Airline", "DMO", "Cruise & Mobility", "Travel Fintech"])
def test_f08_win_rate_and_cycle_respect_vertical_filter(vertical):
    accounts = {a["account_id"]: a for a in _csv("advertiser_accounts")}
    closed = [o for o in _csv("sales_opportunities") if o["stage"] in {"Closed Won", "Closed Lost"} and accounts[o["account_id"]]["vertical"] == vertical]
    won = [o for o in closed if o["stage"] == "Closed Won"]
    cycle = statistics.median((date.fromisoformat(o["close_date"]) - date.fromisoformat(o["created_date"])).days for o in won)
    kpis = _client().get("/api/dashboard/overview", params={"vertical": vertical}).json()["kpis"]
    assert kpis["win_rate"] == round(len(won) / len(closed), 4)
    assert kpis["closed_deal_count"] == len(closed)
    assert kpis["median_sales_cycle_days"] == pytest.approx(cycle, abs=0.05)
    if vertical == "Hotel & Resort":
        assert kpis["win_rate"] == 0.9  # 18/20, previously shown as the company-wide 83.3%


def test_f08_unknown_vertical_rejected():
    assert _client().get("/api/dashboard/overview", params={"vertical": "Bogus"}).status_code == 422


# ---------------------------------------------------------------- F-09 session security

def test_f09_client_selected_session_ids_are_never_adopted():
    r = _client().post(
        "/api/demand/outreach/DRF-ACC-001/decision",
        json={"account_id": "ACC-001", "status": "approved_for_export"},
        headers={"Cookie": "gp_session_id=victim"},
    )
    issued = r.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    assert r.status_code == 200 and issued != "victim" and len(issued) == 43

    # A well-formed but unknown (attacker-minted) ID is also replaced
    forged = "A" * 43
    r2 = _client().post("/api/session/reset", headers={"Cookie": f"gp_session_id={forged}"})
    assert forged not in r2.headers["set-cookie"]

    # X-Session-Id header is ignored entirely
    probe = _client()
    accounts = probe.get("/api/demand/accounts", headers={"X-Session-Id": issued}).json()["accounts"]
    assert next(a for a in accounts if a["account_id"] == "ACC-001")["outreach_approval_status"] == "not_drafted"


def test_f09_no_session_id_in_response_bodies_and_cookie_attributes():
    c = _client()
    meta = c.get("/api/meta").json()
    assert "session_id" not in meta
    r = c.post("/api/session/reset")
    assert "session_id" not in r.json()
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie and "max-age=7200" in cookie


def test_f09_reset_rotates_and_isolation_holds():
    a, b = _client(), _client()
    a.put("/api/demand/icp-weights", json={"vertical_fit": 1, "search_demand_spike": 0, "budget_potential": 0, "signal_recency": 0})
    b.put("/api/demand/icp-weights", json={"vertical_fit": 0, "search_demand_spike": 1, "budget_potential": 0, "signal_recency": 0})
    assert a.get("/api/demand/accounts").json()["icp_weights"]["vertical_fit"] == 1
    assert b.get("/api/demand/accounts").json()["icp_weights"]["vertical_fit"] == 0
    old = a.cookies.get("gp_session_id")
    a.post("/api/session/reset")
    assert a.cookies.get("gp_session_id") != old
    assert a.get("/api/demand/accounts").json()["icp_weights"]["vertical_fit"] == 0.25
    assert b.get("/api/demand/accounts").json()["icp_weights"]["vertical_fit"] == 0


# ---------------------------------------------------------------- F-10 resource protection

def test_f10_identifiers_validated_against_records():
    c = _client()
    assert c.post("/api/demand/outreach/DRF-X999/decision", json={"account_id": "ACC-001", "status": "draft"}).status_code == 422
    assert c.post("/api/demand/outreach/DRF-ACC-999/decision", json={"account_id": "ACC-999", "status": "draft"}).status_code == 404
    assert c.post("/api/product/releases/REL-FAKE/approve", json={"approved": True}).status_code == 404
    assert c.patch("/api/campaigns/CMP-001/assets/AST-NOPE", json={"status": "Approved"}).status_code == 404


def test_f10_request_body_limit_before_buffering():
    c = _client()
    big = b'{"x":"' + b"A" * 70_000 + b'"}'
    assert c.post("/api/product/feedback", content=big, headers={"content-type": "application/json"}).status_code == 413

    def chunks():
        for _ in range(20):
            yield b"A" * 8192

    r = c.post("/api/product/feedback", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_f10_read_only_requests_do_not_allocate_sessions():
    from backend.main import session_store

    before = len(session_store)
    for _ in range(25):
        TestClient(app, base_url="https://testserver").get("/api/demand/accounts")
    assert len(session_store) == before


def test_f10_session_store_bounds_ttl_and_creation_rate():
    store = SessionStore(max_sessions=5, ttl_seconds=60, new_sessions_per_minute=8)
    ids = [store.get_or_create(None)[0].session_id for _ in range(8)]
    assert len(store) <= 5
    with pytest.raises(SessionCapacityError):
        store.get_or_create(None)
    live = store._sessions[ids[-1]]
    live.last_seen -= 120  # idle beyond TTL
    assert store.peek(ids[-1]) is None


def test_f10_per_session_mutation_rate_limit():
    c = _client()
    codes = [c.put("/api/demand/icp-weights", json={"vertical_fit": 0.2, "search_demand_spike": 0.3, "budget_potential": 0.3, "signal_recency": 0.2}).status_code for _ in range(125)]
    assert codes[0] == 200 and 429 in codes


def test_f10_feedback_collection_bounded():
    c = _client()
    body = {"account_id": "ACC-001", "submitted_by": "QA", "submitted_by_team": "Sales", "feedback_type": "bug",
            "product_area": "Campaign Buying", "urgency": "low", "feedback_text": "Bounded collection regression test text"}
    codes = [c.post("/api/product/feedback", json=body).status_code for _ in range(27)]
    assert codes.count(200) == 25 and codes[-1] == 429


# ---------------------------------------------------------------- F-14 NaN / Infinity

@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_f14_non_finite_numbers_return_422_not_500(token):
    c = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
    r = c.post("/api/media/simulate", content=f'{{"segment_id":"SEG-01","budget_usd":{token},"flight_weeks":4}}', headers={"content-type": "application/json"})
    assert r.status_code == 422
    r2 = c.put("/api/demand/icp-weights", content=f'{{"vertical_fit":{token},"search_demand_spike":0,"budget_potential":0,"signal_recency":0}}', headers={"content-type": "application/json"})
    assert r2.status_code == 422
    r3 = c.patch("/api/product/roadmap/POPP-01", content=f'{{"reach":{token},"impact":1,"confidence":0.5,"effort":1}}', headers={"content-type": "application/json"})
    assert r3.status_code == 422


# ---------------------------------------------------------------- F-15 / F-16 provenance

def test_f15_assumed_benchmarks_labelled_and_exposure_defined():
    c = _client()
    segs = c.get("/api/media/segments").json()["segments"]
    for s in segs:
        assert s["benchmark_basis"] == ("realized_delivery" if s["historical_campaigns"] > 0 else "assumed_defaults")
    roadmap = c.get("/api/product/roadmap").json()
    assert "non-additive" in roadmap["exposure_definition"] and "Feb–Nov 2026" in roadmap["exposure_definition"]


def test_f16_release_claims_derived_from_validation_and_replay_cost_is_zero():
    rel = _client().get("/api/product/releases").json()["releases"][0]
    vs = rel["validation_summary"]
    notes = {n["change_id"] for n in rel["result"]["customer_release_notes"]}
    assert vs["internal_only_change_ids"] == ["MTM-315"] and "MTM-315" not in notes
    assert vs["internal_only_excluded_from_customer_notes"] == ["MTM-315"] and vs["internal_only_leaked_ids"] == []
    assert rel["provenance"]["mode"] == "recorded_claude_trace" and "badge" in rel["provenance"]
    assert rel["provenance"]["this_request_api_cost_usd"] == 0.0
    assert "telemetry" not in rel["provenance"]
    brief = _client().post("/api/demand/accounts/ACC-001/brief").json()
    assert brief["provenance"]["historical_capture"]["estimated_cost_usd_at_capture"] > 0
    assert brief["provenance"]["this_request_api_cost_usd"] == 0.0


# ---------------------------------------------------------------- F-17 evaluation code

def test_f17_recorded_traces_pass_genuine_schema_validation():
    traces = json.loads((ROOT / "data/recorded_traces/demo_traces.json").read_text())
    for entry in traces["account_briefs"].values():
        assert validate_against_schema(entry["payload"], ai_service_mod.ACCOUNT_BRIEF_SCHEMA) == []
    for entry in traces["release_briefings"].values():
        assert validate_against_schema(entry["payload"], ai_service_mod.RELEASE_BRIEFING_SCHEMA) == []
    assert validate_against_schema({"ai_recommended_tier": "Tier Z"}, ai_service_mod.ACCOUNT_BRIEF_SCHEMA)


def test_f17_scoring_v2_detects_historical_commercial_failures_and_base_rates():
    assessment = build_assessment()
    cases = {c["case_id"]: c for c in assessment["commercial_recommendations"]["cases"]}
    assert all(c["historical_frozen_keyword_pass"] for c in cases.values())
    assert cases["HO-COM-01"]["invented_numbers"] == [35.0, 48.0]
    assert cases["HO-COM-02"]["recommends_undeliverable_budget"] is True
    assert cases["HO-COM-03"]["substantive_pass"] is True
    assert assessment["commercial_recommendations"]["posthoc_substantive_pass"] == "1/3"
    esc = assessment["feedback_triage"]["escalation"]
    assert esc["positives"] == 1 and esc["majority_class_baseline_correct"] == 9
    tier = assessment["account_tier"]
    assert tier["ai_agrees_with_supplied_deterministic_tier"] == 10 and tier["ai_overrides_of_deterministic_tier"] == 0
    assert binary_metric([True, False], [False, False])["true_positives_found"] == 0
    assert invented_numbers({"recommended_action": "Spend $165k"}, {"amount_usd": 165000}) == []
    assert recommends_undeliverable_budget(
        {"recommended_action": "Run $120,000 now"}, {"inventory_capped": True, "budget_usd": 120000, "effective_spend_usd": 41570.42}
    )


def test_f17_live_call_sends_temperature_and_validates_schema(monkeypatch, tmp_path):
    """No network: a fake Anthropic client captures the request."""
    import sys
    import types

    captured: dict = {}

    class FakeResponse:
        stop_reason = "tool_use"
        usage = types.SimpleNamespace(input_tokens=10, output_tokens=5)
        content = [types.SimpleNamespace(type="tool_use", name="submit_result", input={"headline": 1})]

    class FakeClient:
        def __init__(self, **kw):
            self.messages = self

        def create(self, **kw):
            captured.update(kw)
            return FakeResponse()

    fake_mod = types.SimpleNamespace(
        Anthropic=FakeClient, APIConnectionError=Exception, APITimeoutError=Exception,
        RateLimitError=Exception, APIStatusError=Exception,
    )
    monkeypatch.setitem(sys.modules, "anthropic", fake_mod)
    svc = ai_service_mod.AIService(mode="replay", ledger_path=tmp_path / "ledger.json")
    svc.mode = "live"  # bypass deployment lock inside this isolated unit test only
    with pytest.raises(ai_service_mod.SchemaValidationError):
        svc.call_live_structured("t", "sys", "usr", {"type": "object", "properties": {"headline": {"type": "string"}}, "required": ["headline"]})
    assert captured["temperature"] == 0.0
    ledger = json.loads((tmp_path / "ledger.json").read_text())
    assert ledger["calls"][0]["status"] == "schema_invalid"


# ---------------------------------------------------------------- F-19 / F-20 / F-21

def test_f19_regression_harness_does_not_rewrite_tracked_reports(tmp_path):
    tracked = ROOT / "evals/reports/eval_heldout_replay.json"
    before = hashlib.sha256(tracked.read_bytes()).hexdigest()
    report = run_evaluation(mode="replay", split="heldout", out_dir=tmp_path)
    assert report["all_gates_passed"] is True
    assert {c["experiment_id"] for c in report["fixture_corrections_applied"]} == {"EXP-001", "EXP-002"}
    assert hashlib.sha256(tracked.read_bytes()).hexdigest() == before
    assert (tmp_path / "eval_heldout_replay.json").exists()


def test_f19_frozen_artifacts_intact():
    res = verify_frozen_artifacts()
    assert res["all_frozen_artifacts_intact"], res


def test_f20_modified_sql_loses_verified_badge(monkeypatch, tmp_path):
    sql_copy = tmp_path / "sql"
    shutil.copytree(ROOT / "sql/bigquery", sql_copy)
    monkeypatch.setattr(sql_runner, "SQL_DIR", sql_copy)
    # Unchanged copies stay verified (historical for 02, Stage 6 re-verification for 01)
    assert verification_status("02_funnel_stage_conversion")["evidence_source"] == "stage4_historical"
    assert verification_status("01_qualified_pipeline_coverage")["evidence_source"] == "stage6_revalidation"
    for qid in ("02_funnel_stage_conversion", "01_qualified_pipeline_coverage"):
        (sql_copy / f"{qid}.sql").write_text((sql_copy / f"{qid}.sql").read_text() + "\n-- edited\n")
        vs = verification_status(qid)
        assert vs["status"] == "pending_revalidation_sql_changed" and vs["evidence_source"] is None
        res = AnalyticsRunner(backend="duckdb").execute_allowlisted(qid)
        assert "Pending Renewed BigQuery Verification" in res["engine_badge"]


def test_f20_restoring_superseded_sql_reuses_only_historical_evidence(monkeypatch, tmp_path):
    sql_copy = tmp_path / "sql"
    shutil.copytree(ROOT / "sql/bigquery", sql_copy)
    old = subprocess.run(["git", "show", "eb5d859:sql/bigquery/01_qualified_pipeline_coverage.sql"], cwd=ROOT, capture_output=True, text=True).stdout
    (sql_copy / "01_qualified_pipeline_coverage.sql").write_text(old)
    monkeypatch.setattr(sql_runner, "SQL_DIR", sql_copy)
    vs = verification_status("01_qualified_pipeline_coverage")
    assert vs["evidence_source"] == "stage4_historical" and vs["verified_job_id"].startswith("77ca395c")


def test_f20_corrected_queries_recorded_and_revalidated():
    register = json.loads((ROOT / "data/sql_change_register.json").read_text())["changes"]
    manifest = json.loads((ROOT / "data/bigquery_snapshots/verification_manifest.json").read_text())
    reval = json.loads((ROOT / "data/bigquery_revalidation/stage6/revalidation_manifest.json").read_text())
    assert set(register) == {"01_qualified_pipeline_coverage", "09_revenue_forecast_scenarios"}
    for qid, rec in register.items():
        assert rec["superseded_sql_sha256"] == manifest["queries"][qid]["sql_sha256"]
        assert rec["corrected_sql_sha256"] == verification_status(qid)["current_sql_sha256"] == reval["queries"][qid]["sql_sha256"]
        assert rec["bigquery_status"] == "VERIFIED_STAGE6_REVALIDATION"
        assert rec["stage6_revalidation"]["job_id"] == reval["queries"][qid]["job_id"]
        vs = verification_status(qid)
        assert vs["status"] == "verified_current" and vs["evidence_source"] == "stage6_revalidation"
        assert vs["historical_job_id"] == manifest["queries"][qid]["job_id"]  # historical evidence retained
    for qid in register:
        assert "DATE_DIFF(" not in translate_bigquery_to_duckdb((ROOT / f"sql/bigquery/{qid}.sql").read_text()).upper().replace("DATE_DIFF('", "")


def test_stage6_bigquery_evidence_consistent_and_within_limits():
    from evals.verify_bigquery_evidence import verify_bigquery_evidence

    res = verify_bigquery_evidence()
    assert res["consistent"], res["errors"]
    assert res["stage6_additional_bytes_billed"] <= 100_000_000
    assert res["lifetime_bytes_billed"] <= 500_000_000
    assert all(v["status"] == "verified_current" for v in res["current_status"].values())


def test_stage6_bigquery_outputs_match_independent_source_records():
    snap01 = json.loads((ROOT / "data/bigquery_revalidation/stage6/01_qualified_pipeline_coverage.json").read_text())
    snap09 = json.loads((ROOT / "data/bigquery_revalidation/stage6/09_revenue_forecast_scenarios.json").read_text())
    opps, targets, delivery = _csv("sales_opportunities"), _csv("revenue_targets"), _csv("campaign_delivery_daily")
    qualified = [o for o in opps if o["stage"] in {"Qualified", "Proposal", "Negotiation"}]
    q4 = sum(float(o["amount_usd"]) for o in qualified if "2026-10-01" <= o["close_date"] <= "2026-12-31")
    post = sum(float(o["amount_usd"]) for o in qualified if o["close_date"] > "2026-12-31")
    q4_target = sum(float(t["target_revenue_usd"]) for t in targets if t["quarter"] == "2026-Q4")
    q4_delivered = sum(float(d["spend_usd"]) for d in delivery if "2026-10-01" <= d["report_date"] <= "2026-12-31")
    open_opps = [o for o in opps if o["stage"] not in {"Closed Won", "Closed Lost"}]
    w_out = sum(float(o["amount_usd"]) * float(o["probability"]) for o in open_opps if o["close_date"] >= "2027-01-01")
    bq_q4 = sum(r["q4_qualified_pipeline_usd"] for r in snap01)
    assert bq_q4 == q4 == 340_000.0
    assert sum(r["post_q4_qualified_pipeline_usd"] for r in snap01) == post == 1_516_000.0
    assert round(bq_q4 / q4_target, 3) == 0.155
    assert round(bq_q4 / (q4_target - q4_delivered), 3) == 0.209
    assert sum(r["weighted_open_bookings_usd"] for r in snap09 if not r["within_target_period"]) == pytest.approx(w_out) == 913_500.0


def test_f21_security_headers_docs_disabled_and_build_metadata_untracked():
    r = _client().get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    openapi = _client().get("/openapi.json")
    assert "application/json" not in openapi.headers.get("content-type", "")
    tracked = subprocess.run(["git", "ls-files", "frontend/tsconfig.tsbuildinfo"], cwd=ROOT, capture_output=True, text=True).stdout
    assert tracked.strip() == ""
