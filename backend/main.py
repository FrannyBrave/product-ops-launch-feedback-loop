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
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.ai.service import AIService, is_public_demo_locked
from backend.analytics.sql_runner import (
    AnalyticsRunner,
    load_revalidation_manifest,
    load_sql_change_register,
    load_verification_manifest,
)
from backend.engines.experiments import CI_METHODS, PLANNING_MDE_ABS, analyze_experiment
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
from backend.session_store import (
    MAX_ASSET_OVERRIDES,
    MAX_CUSTOM_FEEDBACK,
    MAX_OUTREACH_DECISIONS,
    MAX_RELEASE_APPROVALS,
    MAX_RICE_OVERRIDES,
    SessionCapacityError,
    SessionState,
    SessionStore,
)
from backend.security import BodySizeLimitMiddleware, SecurityHeadersMiddleware

ROOT_DIR = Path(__file__).resolve().parent.parent
RELEASES_PATH = ROOT_DIR / "data" / "meridian" / "shipped_releases.json"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
SESSION_COOKIE = "gp_session_id"
SESSION_MAX_AGE = 7200
MAX_REQUEST_BODY_BYTES = 64 * 1024
MUTATIONS_PER_SESSION_PER_MINUTE = 120
ALLOWED_VERTICALS = {"DMO", "Hotel & Resort", "Airline", "Cruise & Mobility", "Travel Fintech"}
AS_OF_DATE = date(2026, 11, 28)
EXPANSION_CAPTURE_ASSUMPTION = 0.30

_PUBLIC_LOCK_AT_STARTUP = is_public_demo_locked()

app = FastAPI(
    title="GrowthPilot AI — Commercial Intelligence & Revenue Growth Platform",
    version="1.1.0",
    description="Commercial intelligence platform for fictional Meridian Travel Media (synthetic data, zero visitor API keys).",
    # Interactive API docs are disabled on the locked public deployment.
    docs_url=None if _PUBLIC_LOCK_AT_STARTUP else "/docs",
    redoc_url=None if _PUBLIC_LOCK_AT_STARTUP else "/redoc",
    openapi_url=None if _PUBLIC_LOCK_AT_STARTUP else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH"],
    allow_headers=["Content-Type"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Controlled 422 that never echoes raw inputs (NaN/Infinity previously crashed serialization → HTTP 500)."""
    errors = [
        {"loc": [str(x) for x in err.get("loc", [])], "msg": str(err.get("msg", "Invalid value")), "type": str(err.get("type", "value_error"))}
        for err in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})

session_store = SessionStore()
analytics = AnalyticsRunner()
ai_service = AIService()
routing_table = load_routing()


def _cookie_secure(request: Request) -> bool:
    # Fail closed toward Secure: only an explicit "false" disables it, and HTTPS always enables it.
    return os.environ.get("COOKIE_SECURE", "true").strip().lower() != "false" or request.url.scheme == "https"


def _set_session_cookie(request: Request, response: Response, session_id: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session_id,
        httponly=True,
        secure=_cookie_secure(request),
        samesite="lax",
        max_age=SESSION_MAX_AGE,
        path="/",
    )


def get_session(request: Request, response: Response) -> SessionState:
    """Mutating endpoints: reuse a valid server-issued session (cookie only) or issue a new one.

    Client-selected identifiers (headers or unknown cookies) are never adopted.
    """
    incoming_id = request.cookies.get(SESSION_COOKIE)
    try:
        state, is_new = session_store.get_or_create(incoming_id)
    except SessionCapacityError as exc:
        raise HTTPException(status_code=429, detail=str(exc), headers={"Retry-After": "30"}) from exc
    if is_new or incoming_id != state.session_id:
        _set_session_cookie(request, response, state.session_id)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        if not session_store.record_mutation(state, MUTATIONS_PER_SESSION_PER_MINUTE):
            raise HTTPException(status_code=429, detail="Too many demo actions. Please slow down.", headers={"Retry-After": "30"})
    return state


def get_session_readonly(request: Request) -> SessionState:
    """Read-only endpoints: use the visitor's existing session if valid, else ephemeral defaults.

    Never creates or stores a session, so crawlers and cookie-less clients consume no memory.
    """
    incoming_id = request.cookies.get(SESSION_COOKIE)
    existing = session_store.peek(incoming_id)
    return existing if existing is not None else SessionState(session_id="ephemeral-readonly")


def _validate_vertical(vertical: str | None) -> str | None:
    if vertical in (None, "", "All"):
        return None
    if vertical not in ALLOWED_VERTICALS:
        raise HTTPException(status_code=422, detail=f"Unsupported vertical filter. Allowed: All, {', '.join(sorted(ALLOWED_VERTICALS))}.")
    return vertical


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
def get_meta() -> dict[str, Any]:
    manifest = load_verification_manifest()
    query_status = {q["query_id"]: q["verification_status"] for q in analytics.list_queries()}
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
            "historical_executed_query_count": sum(1 for v in manifest.get("queries", {}).values() if v.get("state") == "DONE"),
            "stage6_revalidated_queries": sorted(load_revalidation_manifest().get("queries", {}).keys()),
            "verified_query_count": sum(1 for v in query_status.values() if v == "verified_current"),
            "pending_revalidation_queries": sorted(q for q, v in query_status.items() if v.startswith("pending_revalidation")),
            "note": "A query counts as currently verified only if its SQL text and input data hashes match Stage 4 historical or Stage 6 re-verification evidence.",
        },
        "session_model": "Anonymous server-issued demo session (HttpOnly cookie). Not user authentication.",
    }


@app.post("/api/session/reset")
def reset_session(request: Request, response: Response, session: SessionState = Depends(get_session)) -> dict[str, Any]:
    try:
        new_state = session_store.reset(session.session_id)
    except SessionCapacityError as exc:
        raise HTTPException(status_code=429, detail=str(exc), headers={"Retry-After": "30"}) from exc
    _set_session_cookie(request, response, new_state.session_id)
    return {"status": "reset", "session_rotated": True}


# ---------------------------------------------------------------------------
# View 1: Commercial Command & Pipeline Intelligence (+ SQL Inspector)
# ---------------------------------------------------------------------------


@app.get("/api/dashboard/overview")
def dashboard_overview(vertical: str | None = None) -> dict[str, Any]:
    vertical = _validate_vertical(vertical)
    cov_res = analytics.execute_allowlisted("01_qualified_pipeline_coverage")
    funnel_res = analytics.execute_allowlisted("02_funnel_stage_conversion")
    s2l_res = analytics.execute_allowlisted("04_signed_to_live_bottlenecks")
    forecast_res = analytics.execute_allowlisted("09_revenue_forecast_scenarios")
    stalled_res = analytics.execute_allowlisted("03_stalled_opportunities_and_velocity")

    cov_rows = cov_res["rows"]
    s2l_rows = s2l_res["rows"]
    stalled_rows = stalled_res["rows"]

    if vertical:
        cov_rows = [r for r in cov_rows if r["vertical"] == vertical]
        s2l_rows = [r for r in s2l_rows if r["vertical"] == vertical]
        stalled_rows = [r for r in stalled_rows if r["vertical"] == vertical]

    total_realized = round(sum(float(r["realized_revenue_usd"]) for r in cov_rows), 2)
    total_target = round(sum(float(r["annual_target_revenue_usd"]) for r in cov_rows), 2)
    total_qual_pipe = round(sum(float(r["qualified_pipeline_usd"]) for r in cov_rows), 2)
    total_weighted_pipe = round(sum(float(r["weighted_pipeline_usd"]) for r in cov_rows), 2)
    q4_pipe = round(sum(float(r["q4_qualified_pipeline_usd"]) for r in cov_rows), 2)
    post_q4_pipe = round(sum(float(r["post_q4_qualified_pipeline_usd"]) for r in cov_rows), 2)
    overdue_pipe = round(sum(float(r["overdue_qualified_pipeline_usd"]) for r in cov_rows), 2)
    q4_target = round(sum(float(r["q4_target_revenue_usd"]) for r in cov_rows), 2)
    q4_realized = round(sum(float(r["q4_realized_revenue_usd"]) for r in cov_rows), 2)
    q4_gap = round(max(0.0, q4_target - q4_realized), 2)

    launched_total = sum(int(r["launched_campaigns"]) for r in s2l_rows)
    weighted_s2l = (
        round(sum(float(r["avg_signed_to_live_days"] or 0) * int(r["launched_campaigns"]) for r in s2l_rows) / max(1, launched_total), 1)
        if launched_total > 0
        else 0.0
    )

    stalled_only = [r for r in stalled_rows if r["is_stalled"]]
    stalled_amount = round(sum(float(r["amount_usd"]) for r in stalled_only), 2)

    # Closed win rate & median won-deal sales cycle — filtered by the SAME vertical as every other KPI.
    cycle_stats = analytics.query_duckdb_raw(
        """
        SELECT
            COUNT(*) AS closed_total,
            SUM(CASE WHEN o.is_won THEN 1 ELSE 0 END) AS closed_won,
            ROUND(MEDIAN(CASE WHEN o.is_won THEN date_diff('day', CAST(o.created_date AS DATE), CAST(o.close_date AS DATE)) END), 1) AS median_sales_cycle_days
        FROM sales_opportunities o
        JOIN advertiser_accounts a ON o.account_id = a.account_id
        WHERE o.stage IN ('Closed Won', 'Closed Lost')
          AND (CAST(? AS VARCHAR) IS NULL OR a.vertical = CAST(? AS VARCHAR))
        """,
        [vertical, vertical],
    )[0]
    closed_total = int(cycle_stats["closed_total"] or 0)
    win_rate = round(float(cycle_stats["closed_won"] or 0) / closed_total, 4) if closed_total else None

    # Outstanding (not yet launched) campaigns: surfaced so the launched-only average is not read in isolation.
    outstanding = analytics.query_duckdb_raw(
        """
        SELECT c.campaign_id, date_diff('day', CAST(c.signed_date AS DATE), DATE '2026-11-28') AS age_days
        FROM campaigns c
        JOIN advertiser_accounts a ON c.account_id = a.account_id
        WHERE (c.actual_launch_date IS NULL OR CAST(c.actual_launch_date AS VARCHAR) = '')
          AND (CAST(? AS VARCHAR) IS NULL OR a.vertical = CAST(? AS VARCHAR))
        """,
        [vertical, vertical],
    )
    outstanding_ages = [int(r["age_days"]) for r in outstanding]
    slowest = max(s2l_rows, key=lambda r: float(r["avg_signed_to_live_days"] or 0)) if s2l_rows else None

    return {
        "filters": {"vertical": vertical or "All"},
        "kpis": {
            "realized_revenue_usd": total_realized,
            "annual_target_revenue_usd": total_target,
            "attainment_rate": round(total_realized / max(1.0, total_target), 4),
            "qualified_pipeline_usd": total_qual_pipe,
            "weighted_pipeline_usd": total_weighted_pipe,
            "q4_qualified_pipeline_usd": q4_pipe,
            "post_q4_qualified_pipeline_usd": post_q4_pipe,
            "overdue_qualified_pipeline_usd": overdue_pipe,
            "q4_target_revenue_usd": q4_target,
            "q4_realized_revenue_usd": q4_realized,
            "q4_remaining_target_gap_usd": q4_gap,
            "q4_coverage_vs_full_target_x": round(q4_pipe / q4_target, 3) if q4_target > 0 else None,
            "q4_coverage_vs_remaining_gap_x": round(q4_pipe / q4_gap, 3) if q4_gap > 0 else None,
            "win_rate": win_rate,
            "closed_deal_count": closed_total,
            "median_sales_cycle_days": cycle_stats["median_sales_cycle_days"],
            "avg_signed_to_live_days": weighted_s2l,
            "avg_signed_to_live_scope": "Launched campaigns only (completed signed-to-live durations).",
            "launched_campaign_count": launched_total,
            "outstanding_campaign_count": len(outstanding_ages),
            "outstanding_campaign_max_age_days": max(outstanding_ages) if outstanding_ages else None,
            "outstanding_campaigns_older_than_launched_avg": sum(1 for a in outstanding_ages if a > weighted_s2l),
            "slowest_vertical": slowest["vertical"] if slowest else None,
            "slowest_vertical_avg_signed_to_live_days": float(slowest["avg_signed_to_live_days"]) if slowest else None,
            "stalled_deal_count": len(stalled_only),
            "stalled_pipeline_usd": stalled_amount,
        },
        "kpi_scope": {
            "vertical_filter_applies_to": "all KPIs, including win rate and median sales cycle",
            "realized_revenue": "Delivered media spend in the dataset window (Feb–Nov 2026), used as the delivered-revenue proxy.",
            "q4_coverage": "Open Qualified/Proposal/Negotiation pipeline with expected close date in 2026-Q4, divided by the full Q4 target and by the remaining Q4 target gap (Q4 target minus Q4 delivered spend).",
            "survivorship_note": "Average signed-to-live covers launched campaigns only; outstanding campaigns are still accruing days and are reported separately.",
        },
        "vertical_breakdown": cov_rows,
        "funnel_stages": funnel_res["rows"],
        "monthly_forecast": forecast_res["rows"],
        "signed_to_live_by_vertical": s2l_rows,
        "provenance": {
            "engine_badge": cov_res["engine_badge"],
            "is_local_emulation": cov_res["is_local_emulation"],
            "verification_status": cov_res["verification_status"],
            "forecast_verification_status": forecast_res["verification_status"],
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
def pipeline_intelligence(vertical: str | None = None) -> dict[str, Any]:
    vertical = _validate_vertical(vertical)
    stalled_res = analytics.execute_allowlisted("03_stalled_opportunities_and_velocity")
    expansion_res = analytics.execute_allowlisted("05_advertiser_spend_and_expansion")

    open_opps = stalled_res["rows"]
    expansion_rows = expansion_res["rows"]
    if vertical:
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
    expansion_sizing = round(sum(float(r["estimated_headroom_usd"]) * EXPANSION_CAPTURE_ASSUMPTION for r in expansion_candidates), 2)

    return {
        "open_opportunities": enriched_opps,
        "stalled_count": sum(1 for o in enriched_opps if o["is_stalled"]),
        "stalled_value_usd": round(sum(float(o["amount_usd"]) for o in enriched_opps if o["is_stalled"]), 2),
        "expansion_candidates": expansion_candidates,
        "estimated_expansion_opportunity_usd": expansion_sizing,
        "expansion_sizing_assumption": (
            f"Illustrative planning assumption: {int(EXPANSION_CAPTURE_ASSUMPTION * 100)}% capture of headroom, where headroom = "
            "annual media potential minus dataset-window delivered spend. Not a forecast of realized revenue."
        ),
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
    session: SessionState = Depends(get_session_readonly),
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
            "crm_recorded_icp_tier": row["icp_tier"],
            "tier_note": "crm_recorded_icp_tier is the legacy CRM label stored in the synthetic data; icp.recommended_tier is the current deterministic score-based tier and drives prioritization.",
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
def generate_account_brief(account_id: str, session: SessionState = Depends(get_session_readonly)) -> dict[str, Any]:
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
    if draft_id != f"DRF-{payload.account_id}":
        raise HTTPException(status_code=422, detail="draft_id must correspond to the supplied account_id (DRF-<account_id>).")
    if not analytics.query_duckdb_raw("SELECT account_id FROM advertiser_accounts WHERE account_id = ?", [payload.account_id]):
        raise HTTPException(status_code=404, detail="Account not found.")
    if draft_id not in session.outreach_decisions and len(session.outreach_decisions) >= MAX_OUTREACH_DECISIONS:
        raise HTTPException(status_code=429, detail="Session outreach decision limit reached. Reset session to continue.")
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
    segments = []
    for row in res["rows"]:
        has_history = int(row.get("historical_campaigns") or 0) > 0
        segments.append({
            **row,
            "benchmark_basis": "realized_delivery" if has_history else "assumed_defaults",
            "roas_basis_note": (
                "Realized from historical delivery in this segment."
                if has_history
                else "No historical delivery: eCPM/CTR/CVR fall back to catalog benchmarks and ROAS to an ASSUMED 3.2x default (not realized performance)."
            ),
        })
    return {
        "segments": segments,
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
def campaign_launches(session: SessionState = Depends(get_session_readonly)) -> dict[str, Any]:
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
    if asset_id not in session.asset_status_overrides and len(session.asset_status_overrides) >= MAX_ASSET_OVERRIDES:
        raise HTTPException(status_code=429, detail="Session asset override limit reached. Reset session to continue.")
    session.asset_status_overrides[asset_id] = payload.status
    return {"campaign_id": campaign_id, "asset_id": asset_id, "status": payload.status, "scope": "visitor_session"}


@app.post("/api/campaigns/{campaign_id}/blocker-summary")
def campaign_blocker_summary(campaign_id: str, session: SessionState = Depends(get_session_readonly)) -> dict[str, Any]:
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
            "observational_locked_count": sum(1 for e in analyzed if e["verdict_code"] in {"observational_locked", "design_locked"}),
            "in_progress_count": sum(1 for e in analyzed if e["verdict_code"] == "in_progress"),
            "significant_underpowered_count": sum(1 for e in analyzed if e["verdict_reason_code"] == "significant_underpowered"),
        },
        "methodology": {
            "per_arm_ci": CI_METHODS["per_arm"],
            "difference_ci": CI_METHODS["difference"],
            "planning_mde_abs": PLANNING_MDE_ABS,
            "limitations": [
                f"No multiple-comparison correction across the {len(analyzed)} registry experiments (expect ~1 false positive per 20 independent tests at alpha 0.05).",
                "Sample-ratio-mismatch check assumes a planned 1:1 allocation.",
                "Fixed-horizon tests: no sequential/alpha-spending correction, so running tests receive no interim verdict.",
                "Overlapping per-arm intervals do not by themselves imply a non-significant difference; use the lift interval.",
            ],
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
            COALESCE((SELECT SUM(d.spend_usd) FROM campaigns c JOIN campaign_delivery_daily d ON c.campaign_id = d.campaign_id WHERE c.account_id = a.account_id), 0) AS dataset_window_spend_usd
        FROM advertiser_accounts a
        """
    )
    return {
        r["account_id"]: {
            "open_pipeline_usd": float(r["open_pipeline_usd"]),
            "dataset_window_spend_usd": float(r["dataset_window_spend_usd"]),
        }
        for r in rows
    }


@app.get("/api/product/feedback")
def product_feedback(session: SessionState = Depends(get_session_readonly)) -> dict[str, Any]:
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
    if len(session.custom_feedback) >= MAX_CUSTOM_FEEDBACK:
        raise HTTPException(status_code=429, detail=f"Session feedback submission limit ({MAX_CUSTOM_FEEDBACK}) reached. Reset session to continue.")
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
def product_roadmap(session: SessionState = Depends(get_session_readonly)) -> dict[str, Any]:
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
        "exposure_definition": (
            "Revenue exposure = open pipeline (bookings) + dataset-window (Feb–Nov 2026) delivered spend of the DISTINCT accounts "
            "linked to each opportunity. SQL column 'linked_trailing_spend_usd' holds that dataset-window spend (the historical "
            "column name is kept so the verified BigQuery query is unchanged). Exposure is not incremental revenue impact and is "
            "non-additive across opportunities (accounts can be linked to several)."
        ),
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
    if product_opp_id not in session.rice_overrides and len(session.rice_overrides) >= MAX_RICE_OVERRIDES:
        raise HTTPException(status_code=429, detail="Session RICE override limit reached. Reset session to continue.")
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
def product_releases(session: SessionState = Depends(get_session_readonly)) -> dict[str, Any]:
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
    known_ids = {r["release_id"] for r in json.loads(RELEASES_PATH.read_text(encoding="utf-8"))}
    if release_id not in known_ids:
        raise HTTPException(status_code=404, detail="Release not found.")
    if release_id not in session.release_approvals and len(session.release_approvals) >= MAX_RELEASE_APPROVALS:
        raise HTTPException(status_code=429, detail="Session release approval limit reached. Reset session to continue.")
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
