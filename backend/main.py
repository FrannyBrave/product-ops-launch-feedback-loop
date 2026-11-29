"""GrowthPilot AI — FastAPI Application Entrypoint.

Serves the 5 consolidated commercial growth views with strict deterministic-vs-AI
separation, zero visitor API keys, isolated visitor sessions, and transparent SQL provenance.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.ai.service import AIService, is_public_demo_locked
from backend.analytics.sql_runner import AnalyticsRunner, load_verification_manifest
from backend.engines.experiments import analyze_experiment
from backend.engines.icp_scorer import ICPWeights, score_account_icp
from backend.engines.media_planner import PLACEMENT_MULTIPLIERS, simulate_media_plan
from backend.engines.product_ops import (
    build_deduplicated_themes,
    calculate_rice,
    load_routing,
    route_feedback_item,
    sanitize_csv_cell,
    validate_feedback_triage,
)
from backend.schemas import (
    AssetStatusUpdate,
    FeedbackSubmitRequest,
    ICPWeightsUpdate,
    MediaSimulationRequest,
    OutreachDecisionRequest,
    ReleaseApprovalRequest,
    RiceUpdateRequest,
)
from backend.session_store import SessionState, SessionStore

ROOT_DIR = Path(__file__).resolve().parent.parent
RELEASES_PATH = ROOT_DIR / "data" / "meridian" / "shipped_releases.json"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
SESSION_COOKIE = "gp_session_id"

app = FastAPI(
    title="GrowthPilot AI — Commercial Intelligence & Revenue Growth Platform",
    version="1.0.0",
    description="Commercial intelligence platform for fictional Meridian Travel Media (synthetic data, zero visitor API keys).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

session_store = SessionStore()
analytics = AnalyticsRunner()
ai_service = AIService()
routing_table = load_routing()


def get_session(request: Request, response: Response) -> SessionState:
    incoming_id = request.headers.get("X-Session-Id") or request.cookies.get(SESSION_COOKIE)
    state, is_new = session_store.get_or_create(incoming_id)
    cookie_secure = os.environ.get("COOKIE_SECURE", "false").lower() == "true" or request.url.scheme == "https"
    if is_new or request.cookies.get(SESSION_COOKIE) != state.session_id:
        response.set_cookie(
            key=SESSION_COOKIE,
            value=state.session_id,
            httponly=True,
            secure=cookie_secure,
            samesite="lax",
            max_age=7200,
        )
    return state


# ---------------------------------------------------------------------------
# Meta & Session Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "public_demo_lock": is_public_demo_locked(),
        "demo_mode": ai_service.mode,
        "analytics_backend": analytics.backend,
    }


@app.get("/api/meta")
def get_meta(session: SessionState = Depends(get_session)) -> dict[str, Any]:
    manifest = load_verification_manifest()
    return {
        "product": "GrowthPilot AI",
        "company": "Meridian Travel Media (Fictional B2B Travel Media Network)",
        "affiliation_notice": "Independent concept product using 100% synthetic data. Not affiliated with Hopper or any real advertiser.",
        "public_demo_lock": is_public_demo_locked(),
        "demo_mode": ai_service.mode,
        "live_ai_enabled": ai_service.mode == "live",
        "external_messaging_enabled": False,
        "analytics_backend": analytics.backend,
        "bigquery_manifest": {
            "status": manifest.get("status"),
            "verified_at": manifest.get("verified_at"),
            "dataset": manifest.get("dataset"),
            "verified_query_count": len(manifest.get("queries", {})),
        },
        "session_id": session.session_id,
    }


@app.post("/api/session/reset")
def reset_session(session: SessionState = Depends(get_session)) -> dict[str, Any]:
    new_state = session_store.reset(session.session_id)
    return {"status": "reset", "session_id": new_state.session_id}


# ---------------------------------------------------------------------------
# View 1: Commercial Command & Pipeline Intelligence (+ SQL Inspector)
# ---------------------------------------------------------------------------


@app.get("/api/dashboard/overview")
def dashboard_overview(vertical: str | None = None, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    cov_res = analytics.execute_allowlisted("01_qualified_pipeline_coverage")
    funnel_res = analytics.execute_allowlisted("02_funnel_stage_conversion")
    s2l_res = analytics.execute_allowlisted("04_signed_to_live_bottlenecks")
    forecast_res = analytics.execute_allowlisted("09_revenue_forecast_scenarios")
    stalled_res = analytics.execute_allowlisted("03_stalled_opportunities_and_velocity")

    cov_rows = cov_res["rows"]
    s2l_rows = s2l_res["rows"]
    stalled_rows = stalled_res["rows"]

    if vertical and vertical != "All":
        cov_rows = [r for r in cov_rows if r["vertical"] == vertical]
        s2l_rows = [r for r in s2l_rows if r["vertical"] == vertical]
        stalled_rows = [r for r in stalled_rows if r["vertical"] == vertical]

    total_realized = round(sum(float(r["realized_revenue_usd"]) for r in cov_rows), 2)
    total_target = round(sum(float(r["annual_target_revenue_usd"]) for r in cov_rows), 2)
    total_qual_pipe = round(sum(float(r["qualified_pipeline_usd"]) for r in cov_rows), 2)
    total_weighted_pipe = round(sum(float(r["weighted_pipeline_usd"]) for r in cov_rows), 2)

    launched_total = sum(int(r["launched_campaigns"]) for r in s2l_rows)
    weighted_s2l = (
        round(sum(float(r["avg_signed_to_live_days"] or 0) * int(r["launched_campaigns"]) for r in s2l_rows) / max(1, launched_total), 1)
        if launched_total > 0
        else 0.0
    )

    stalled_only = [r for r in stalled_rows if r["is_stalled"]]
    stalled_amount = round(sum(float(r["amount_usd"]) for r in stalled_only), 2)

    # Closed win rate & median cycle from DuckDB
    cycle_stats = analytics.query_duckdb_raw(
        """
        SELECT
            COUNT(*) AS closed_total,
            SUM(CASE WHEN is_won THEN 1 ELSE 0 END) AS closed_won,
            ROUND(MEDIAN(CASE WHEN is_won THEN date_diff('day', CAST(created_date AS DATE), CAST(close_date AS DATE)) END), 1) AS median_sales_cycle_days
        FROM sales_opportunities
        WHERE stage IN ('Closed Won', 'Closed Lost')
        """
    )[0]
    win_rate = round(float(cycle_stats["closed_won"]) / max(1, int(cycle_stats["closed_total"])), 4)

    return {
        "filters": {"vertical": vertical or "All"},
        "kpis": {
            "realized_revenue_usd": total_realized,
            "annual_target_revenue_usd": total_target,
            "attainment_rate": round(total_realized / max(1.0, total_target), 4),
            "qualified_pipeline_usd": total_qual_pipe,
            "weighted_pipeline_usd": total_weighted_pipe,
            "win_rate": win_rate,
            "median_sales_cycle_days": cycle_stats["median_sales_cycle_days"],
            "avg_signed_to_live_days": weighted_s2l,
            "stalled_deal_count": len(stalled_only),
            "stalled_pipeline_usd": stalled_amount,
        },
        "vertical_breakdown": cov_rows,
        "funnel_stages": funnel_res["rows"],
        "monthly_forecast": forecast_res["rows"],
        "signed_to_live_by_vertical": s2l_rows,
        "provenance": {
            "engine_badge": cov_res["engine_badge"],
            "is_local_emulation": cov_res["is_local_emulation"],
            "query_ids": [
                "01_qualified_pipeline_coverage",
                "02_funnel_stage_conversion",
                "03_stalled_opportunities_and_velocity",
                "04_signed_to_live_bottlenecks",
                "09_revenue_forecast_scenarios",
            ],
        },
    }


@app.get("/api/pipeline/intelligence")
def pipeline_intelligence(vertical: str | None = None, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    stalled_res = analytics.execute_allowlisted("03_stalled_opportunities_and_velocity")
    expansion_res = analytics.execute_allowlisted("05_advertiser_spend_and_expansion")

    open_opps = stalled_res["rows"]
    expansion_rows = expansion_res["rows"]
    if vertical and vertical != "All":
        open_opps = [r for r in open_opps if r["vertical"] == vertical]
        expansion_rows = [r for r in expansion_rows if r["vertical"] == vertical]

    enriched_opps = []
    for o in open_opps:
        if o["is_stalled"]:
            action = (
                f"Stalled {o['days_in_current_stage']}d in {o['stage']}: Send transparent benchmark scenario "
                f"and confirm creative/pixel timeline with {o['account_name']} executive buyer."
            )
        else:
            action = f"Healthy momentum ({o['days_in_current_stage']}d in {o['stage']}): Prepare Sales-to-Ad-Ops kickoff packet ahead of {o['close_date']}."
        enriched_opps.append({**o, "recommended_next_action": action})

    expansion_candidates = [r for r in expansion_rows if r["expansion_ready"]]
    expansion_sizing = round(sum(float(r["estimated_headroom_usd"]) * 0.30 for r in expansion_candidates), 2)

    return {
        "open_opportunities": enriched_opps,
        "stalled_count": sum(1 for o in enriched_opps if o["is_stalled"]),
        "stalled_value_usd": round(sum(float(o["amount_usd"]) for o in enriched_opps if o["is_stalled"]), 2),
        "expansion_candidates": expansion_candidates,
        "estimated_expansion_opportunity_usd": expansion_sizing,
        "all_advertiser_performance": expansion_rows,
        "provenance": {
            "engine_badge": stalled_res["engine_badge"],
            "query_ids": ["03_stalled_opportunities_and_velocity", "05_advertiser_spend_and_expansion"],
        },
    }


@app.get("/api/sql/queries")
def list_sql_queries() -> dict[str, Any]:
    return {
        "analytics_backend": analytics.backend,
        "bigquery_manifest": load_verification_manifest(),
        "queries": analytics.list_queries(),
    }


@app.get("/api/sql/queries/{query_id}")
def run_sql_query(query_id: str) -> dict[str, Any]:
    try:
        return analytics.execute_allowlisted(query_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# View 2: AI Demand Generation Studio
# ---------------------------------------------------------------------------


@app.get("/api/demand/accounts")
def demand_accounts(
    vertical: str | None = None,
    status: str | None = None,
    session: SessionState = Depends(get_session),
) -> dict[str, Any]:
    gap_rows = analytics.execute_allowlisted("06_account_segmentation_and_demand_gaps")["rows"]
    all_signals = analytics.query_duckdb_raw("SELECT * FROM buying_signals ORDER BY strength_score DESC")
    all_contacts = analytics.query_duckdb_raw("SELECT * FROM account_contacts")
    all_accounts = analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts")
    acc_map = {a["account_id"]: a for a in all_accounts}

    sigs_by_acc: dict[str, list[dict[str, Any]]] = {}
    for s in all_signals:
        sigs_by_acc.setdefault(s["account_id"], []).append(s)

    contacts_by_acc: dict[str, list[dict[str, Any]]] = {}
    for c in all_contacts:
        contacts_by_acc.setdefault(c["account_id"], []).append(c)

    scored = []
    for row in gap_rows:
        aid = row["account_id"]
        if vertical and vertical != "All" and row["vertical"] != vertical:
            continue
        if status and status != "All" and row["account_status"] != status:
            continue
        acc = acc_map[aid]
        sigs = sigs_by_acc.get(aid, [])
        icp = score_account_icp(acc, sigs, float(row["avg_yoy_search_growth"] or 0.0), session.icp_weights)
        draft_id = f"DRF-{aid}"
        decision = session.outreach_decisions.get(draft_id)
        scored.append({
            **row,
            "owner_rep": acc["owner_rep"],
            "hq_market": acc["hq_market"],
            "primary_segment_id": acc["primary_segment_id"],
            "contacts": contacts_by_acc.get(aid, []),
            "signals": sigs,
            "icp": icp,
            "outreach_approval_status": decision["status"] if decision else "not_drafted",
        })

    scored.sort(key=lambda x: (-x["icp"]["icp_score"], x["realized_spend_usd"]))
    return {
        "icp_weights": {
            "vertical_fit": session.icp_weights.vertical_fit,
            "search_demand_spike": session.icp_weights.search_demand_spike,
            "budget_potential": session.icp_weights.budget_potential,
            "signal_recency": session.icp_weights.signal_recency,
        },
        "total_accounts": len(scored),
        "accounts": scored,
    }


@app.put("/api/demand/icp-weights")
def update_icp_weights(payload: ICPWeightsUpdate, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    session.icp_weights = ICPWeights(
        vertical_fit=payload.vertical_fit,
        search_demand_spike=payload.search_demand_spike,
        budget_potential=payload.budget_potential,
        signal_recency=payload.signal_recency,
    )
    return {"status": "updated", "weights": session.icp_weights.normalized().__dict__}


@app.post("/api/demand/accounts/{account_id}/brief")
def generate_account_brief(account_id: str, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    acc_rows = analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts WHERE account_id = ?", [account_id])
    if not acc_rows:
        raise HTTPException(status_code=404, detail=f"Account '{account_id}' not found.")
    account = acc_rows[0]
    contacts = analytics.query_duckdb_raw("SELECT * FROM account_contacts WHERE account_id = ?", [account_id])
    signals = analytics.query_duckdb_raw("SELECT * FROM buying_signals WHERE account_id = ? ORDER BY strength_score DESC", [account_id])
    seg_rows = analytics.query_duckdb_raw("SELECT * FROM audience_segments WHERE segment_id = ?", [account["primary_segment_id"]])
    segment = seg_rows[0]
    demand_rows = analytics.query_duckdb_raw(
        "SELECT AVG(yoy_search_growth) AS g FROM search_booking_demand WHERE segment_id = ? AND CAST(month_start AS DATE) >= DATE '2026-09-01'",
        [account["primary_segment_id"]],
    )
    avg_yoy = float(demand_rows[0]["g"] or 0.0)
    icp = score_account_icp(account, signals, avg_yoy, session.icp_weights)

    brief = ai_service.generate_account_brief_and_outreach(account, contacts, signals, icp, segment)
    draft_id = brief["draft_id"]
    if draft_id in session.outreach_decisions:
        saved = session.outreach_decisions[draft_id]
        brief["approval_status"] = saved["status"]
        if saved.get("email_subject"):
            brief["payload"]["email_subject"] = saved["email_subject"]
        if saved.get("email_draft"):
            brief["payload"]["email_draft"] = saved["email_draft"]
        if saved.get("linkedin_draft"):
            brief["payload"]["linkedin_draft"] = saved["linkedin_draft"]
        brief["reviewer_note"] = saved.get("reviewer_note")
        brief["decided_at"] = saved.get("decided_at")
    return brief


@app.post("/api/demand/outreach/{draft_id}/decision")
def decide_outreach(draft_id: str, payload: OutreachDecisionRequest, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    record = {
        "draft_id": draft_id,
        "account_id": payload.account_id,
        "status": payload.status,
        "email_subject": payload.email_subject,
        "email_draft": payload.email_draft,
        "linkedin_draft": payload.linkedin_draft,
        "reviewer_note": payload.reviewer_note,
        "decided_at": datetime.now(timezone.utc).isoformat(),
        "external_transmission": "DISABLED — Draft stored strictly in visitor session.",
    }
    session.outreach_decisions[draft_id] = record
    return record


# ---------------------------------------------------------------------------
# View 3: Campaign Activation (Signed-to-Live) & Media Planner
# ---------------------------------------------------------------------------


@app.get("/api/media/segments")
def media_segments() -> dict[str, Any]:
    res = analytics.execute_allowlisted("07_campaign_performance_benchmarks")
    return {
        "segments": res["rows"],
        "placements": [
            {"key": k, "label": v["label"], "cpm_mult": v["cpm_mult"], "ctr_mult": v["ctr_mult"], "cvr_mult": v["cvr_mult"]}
            for k, v in PLACEMENT_MULTIPLIERS.items()
        ],
        "provenance": {"engine_badge": res["engine_badge"], "query_id": "07_campaign_performance_benchmarks"},
    }


@app.post("/api/media/simulate")
def media_simulate(payload: MediaSimulationRequest) -> dict[str, Any]:
    res = analytics.execute_allowlisted("07_campaign_performance_benchmarks")
    seg = next((s for s in res["rows"] if s["segment_id"] == payload.segment_id), None)
    if not seg:
        raise HTTPException(status_code=404, detail=f"Segment '{payload.segment_id}' not found.")
    sim = simulate_media_plan(seg, payload.budget_usd, payload.flight_weeks, payload.placement_mix)
    narrative = ai_service.generate_media_plan_narrative(sim, payload.advertiser_name)
    return {**sim, "advertiser_brief": narrative}


@app.get("/api/campaigns/launches")
def campaign_launches(session: SessionState = Depends(get_session)) -> dict[str, Any]:
    bottlenecks = analytics.execute_allowlisted("04_signed_to_live_bottlenecks")
    campaigns = analytics.query_duckdb_raw(
        """
        SELECT c.*, a.account_name, a.vertical, a.owner_rep, s.segment_name
        FROM campaigns c
        JOIN advertiser_accounts a ON c.account_id = a.account_id
        JOIN audience_segments s ON c.segment_id = s.segment_id
        ORDER BY CASE WHEN c.actual_launch_date IS NULL OR CAST(c.actual_launch_date AS VARCHAR) = '' THEN 0 ELSE 1 END,
                 c.signed_date DESC
        """
    )
    all_assets = analytics.query_duckdb_raw("SELECT * FROM creative_asset_requirements ORDER BY asset_id")
    assets_by_cmp: dict[str, list[dict[str, Any]]] = {}
    for a in all_assets:
        override_status = session.asset_status_overrides.get(a["asset_id"])
        item = {**a, "status": override_status or a["status"], "session_modified": override_status is not None}
        assets_by_cmp.setdefault(a["campaign_id"], []).append(item)

    enriched = []
    for c in campaigns:
        c_assets = assets_by_cmp.get(c["campaign_id"], [])
        approved_cnt = sum(1 for a in c_assets if a["status"] == "Approved")
        is_prelaunch = not c.get("actual_launch_date")
        if is_prelaunch:
            computed_status = "Ready to Traffic" if approved_cnt == len(c_assets) else "Blocked"
        else:
            computed_status = c["status"]
        enriched.append({
            **c,
            "is_prelaunch": is_prelaunch,
            "computed_status": computed_status,
            "assets_approved": approved_cnt,
            "assets_total": len(c_assets),
            "readiness_pct": round((approved_cnt / max(1, len(c_assets))) * 100),
            "assets": c_assets,
        })

    return {
        "prelaunch_campaigns": [c for c in enriched if c["is_prelaunch"]],
        "recent_launched_campaigns": [c for c in enriched if not c["is_prelaunch"]][:15],
        "bottlenecks_by_vertical": bottlenecks["rows"],
        "provenance": {"engine_badge": bottlenecks["engine_badge"], "query_id": "04_signed_to_live_bottlenecks"},
    }


@app.patch("/api/campaigns/{campaign_id}/assets/{asset_id}")
def update_asset_status(
    campaign_id: str,
    asset_id: str,
    payload: AssetStatusUpdate,
    session: SessionState = Depends(get_session),
) -> dict[str, Any]:
    rows = analytics.query_duckdb_raw(
        "SELECT * FROM creative_asset_requirements WHERE campaign_id = ? AND asset_id = ?",
        [campaign_id, asset_id],
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Campaign asset not found.")
    session.asset_status_overrides[asset_id] = payload.status
    return {"campaign_id": campaign_id, "asset_id": asset_id, "status": payload.status, "scope": "visitor_session"}


@app.post("/api/campaigns/{campaign_id}/blocker-summary")
def campaign_blocker_summary(campaign_id: str, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    rows = analytics.query_duckdb_raw("SELECT * FROM campaigns WHERE campaign_id = ?", [campaign_id])
    if not rows:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    assets = analytics.query_duckdb_raw("SELECT * FROM creative_asset_requirements WHERE campaign_id = ?", [campaign_id])
    merged_assets = [{**a, "status": session.asset_status_overrides.get(a["asset_id"], a["status"])} for a in assets]
    return ai_service.summarize_launch_blockers(rows[0], merged_assets)


# ---------------------------------------------------------------------------
# View 4: Growth Experimentation Lab
# ---------------------------------------------------------------------------


@app.get("/api/experiments")
def list_experiments(channel: str | None = None) -> dict[str, Any]:
    sql_res = analytics.execute_allowlisted("08_experiment_channel_outcomes")
    raw_exps = analytics.query_duckdb_raw("SELECT * FROM growth_experiments ORDER BY start_date DESC")
    analyzed = [analyze_experiment(e) for e in raw_exps]
    if channel and channel != "All":
        analyzed = [e for e in analyzed if e["channel"] == channel]

    return {
        "summary": {
            "total": len(analyzed),
            "scale_count": sum(1 for e in analyzed if e["verdict_code"] == "scale"),
            "iterate_count": sum(1 for e in analyzed if e["verdict_code"] == "iterate"),
            "stop_count": sum(1 for e in analyzed if e["verdict_code"] == "stop"),
            "observational_locked_count": sum(1 for e in analyzed if e["verdict_code"] == "observational_locked"),
        },
        "experiments": analyzed,
        "provenance": {"engine_badge": sql_res["engine_badge"], "query_id": "08_experiment_channel_outcomes"},
    }


# ---------------------------------------------------------------------------
# View 5: Product Intelligence & Revenue Roadmap (Evolved Repo Core)
# ---------------------------------------------------------------------------


def _account_revenue_exposure() -> dict[str, dict[str, float]]:
    rows = analytics.query_duckdb_raw(
        """
        SELECT
            a.account_id,
            COALESCE((SELECT SUM(o.amount_usd) FROM sales_opportunities o WHERE o.account_id = a.account_id AND o.stage NOT IN ('Closed Won', 'Closed Lost')), 0) AS open_pipeline_usd,
            COALESCE((SELECT SUM(d.spend_usd) FROM campaigns c JOIN campaign_delivery_daily d ON c.campaign_id = d.campaign_id WHERE c.account_id = a.account_id), 0) AS trailing_spend_usd
        FROM advertiser_accounts a
        """
    )
    return {
        r["account_id"]: {
            "open_pipeline_usd": float(r["open_pipeline_usd"]),
            "trailing_spend_usd": float(r["trailing_spend_usd"]),
        }
        for r in rows
    }


@app.get("/api/product/feedback")
def product_feedback(session: SessionState = Depends(get_session)) -> dict[str, Any]:
    base_fb = analytics.query_duckdb_raw("SELECT * FROM customer_feedback ORDER BY created_date DESC")
    all_fb = list(reversed(session.custom_feedback)) + base_fb
    accounts = {a["account_id"]: a for a in analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts")}
    opps = {p["product_opp_id"]: p for p in analytics.query_duckdb_raw("SELECT * FROM product_opportunities")}
    exposure = _account_revenue_exposure()

    routed_items = []
    for f in all_fb:
        route_info = route_feedback_item(f["product_area"], routing_table)
        acc = accounts.get(f["account_id"], {})
        routed_items.append({
            **f,
            "account_name": acc.get("account_name", f["account_id"]),
            "account_vertical": acc.get("vertical", ""),
            "routed_owner": route_info["owner"],
            "routed_slack": route_info["slack"],
        })

    themes = build_deduplicated_themes(all_fb, opps, accounts, exposure)
    warnings = validate_feedback_triage(routed_items, themes, all_fb)

    # Ensure urgent escalations are ALWAYS surfaced even if needs_clarification=True (audit fix!)
    escalations = [f for f in routed_items if f.get("escalate_now")]
    clarifications = [f for f in routed_items if f.get("needs_clarification")]

    return {
        "total_items": len(routed_items),
        "escalation_count": len(escalations),
        "clarification_count": len(clarifications),
        "escalations": escalations,
        "clarifications": clarifications,
        "themes": themes,
        "items": routed_items,
        "validation_warnings": warnings,
        "routing_table": routing_table,
    }


@app.post("/api/product/feedback")
def submit_feedback(payload: FeedbackSubmitRequest, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    if len(session.custom_feedback) >= 25:
        raise HTTPException(status_code=429, detail="Session feedback submission limit (25) reached. Reset session to continue.")
    acc = analytics.query_duckdb_raw("SELECT * FROM advertiser_accounts WHERE account_id = ?", [payload.account_id])
    if not acc:
        raise HTTPException(status_code=404, detail=f"Account '{payload.account_id}' not found.")
    clean_text = sanitize_csv_cell(payload.feedback_text.strip())
    clean_submitter = sanitize_csv_cell(payload.submitted_by.strip())
    needs_clar = payload.product_area == "Unclear" or len(clean_text) < 25
    clar_q = (
        "Could you specify which Meridian placement, workflow, or reporting screen is impacted and the business effect?"
        if needs_clar
        else ""
    )
    new_id = f"FB-S{len(session.custom_feedback) + 1:03d}"
    item = {
        "feedback_id": new_id,
        "account_id": payload.account_id,
        "product_opp_id": payload.product_opp_id or "",
        "submitted_by": clean_submitter,
        "submitted_by_team": payload.submitted_by_team,
        "feedback_type": payload.feedback_type,
        "product_area": payload.product_area,
        "urgency": payload.urgency,
        "escalate_now": payload.escalate_now,
        "needs_clarification": needs_clar,
        "clarifying_question": clar_q,
        "feedback_text": clean_text,
        "created_date": date(2026, 11, 28).isoformat(),
        "session_submitted": True,
    }
    session.custom_feedback.append(item)
    route_info = route_feedback_item(item["product_area"], routing_table)
    return {**item, "routed_owner": route_info["owner"], "routed_slack": route_info["slack"]}


@app.get("/api/product/roadmap")
def product_roadmap(session: SessionState = Depends(get_session)) -> dict[str, Any]:
    sql_res = analytics.execute_allowlisted("10_product_feedback_revenue_impact")
    rows = []
    for r in sql_res["rows"]:
        pid = r["product_opp_id"]
        ov = session.rice_overrides.get(pid)
        if ov:
            reach = ov["reach"]
            impact = ov["impact"]
            conf = ov["confidence"]
            effort = ov["effort"]
            status = ov.get("status") or r["status"]
            rice = calculate_rice(reach, impact, conf, effort)
            rows.append({
                **r,
                "reach": reach,
                "impact": impact,
                "confidence": conf,
                "effort": effort,
                "status": status,
                "rice_score": rice,
                "session_modified": True,
            })
        else:
            rows.append({**r, "session_modified": False})

    rows.sort(key=lambda x: (-float(x["total_revenue_exposure_usd"]), -float(x["rice_score"])))
    return {
        "opportunities": rows,
        "provenance": {"engine_badge": sql_res["engine_badge"], "query_id": "10_product_feedback_revenue_impact"},
    }


@app.patch("/api/product/roadmap/{product_opp_id}")
def update_roadmap_rice(
    product_opp_id: str,
    payload: RiceUpdateRequest,
    session: SessionState = Depends(get_session),
) -> dict[str, Any]:
    exists = analytics.query_duckdb_raw("SELECT product_opp_id FROM product_opportunities WHERE product_opp_id = ?", [product_opp_id])
    if not exists:
        raise HTTPException(status_code=404, detail=f"Product opportunity '{product_opp_id}' not found.")
    rice = calculate_rice(payload.reach, payload.impact, payload.confidence, payload.effort)
    session.rice_overrides[product_opp_id] = {
        "reach": payload.reach,
        "impact": payload.impact,
        "confidence": payload.confidence,
        "effort": payload.effort,
        "status": payload.status,
    }
    return {"product_opp_id": product_opp_id, "rice_score": rice, "scope": "visitor_session"}


@app.get("/api/product/releases")
def product_releases(session: SessionState = Depends(get_session)) -> dict[str, Any]:
    releases = json.loads(RELEASES_PATH.read_text(encoding="utf-8"))
    out = []
    for rel in releases:
        briefing = ai_service.get_release_briefing(rel)
        approval = session.release_approvals.get(rel["release_id"])
        out.append({
            **briefing,
            "changes": rel["changes"],
            "approval": approval or {"approved": False, "reviewer_note": None, "approved_at": None},
        })
    return {"releases": out}


@app.post("/api/product/releases/{release_id}/approve")
def approve_release(
    release_id: str,
    payload: ReleaseApprovalRequest,
    session: SessionState = Depends(get_session),
) -> dict[str, Any]:
    record = {
        "release_id": release_id,
        "approved": payload.approved,
        "reviewer_note": payload.reviewer_note,
        "approved_at": datetime.now(timezone.utc).isoformat() if payload.approved else None,
        "scope": "visitor_session",
    }
    session.release_approvals[release_id] = record
    return record


# ---------------------------------------------------------------------------
# Static Frontend Serving (Single-Container Production Mode)
# ---------------------------------------------------------------------------

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")
        index = FRONTEND_DIST / "index.html"
        if index.exists():
            return FileResponse(str(index))
        raise HTTPException(status_code=404, detail="Frontend build not found.")
