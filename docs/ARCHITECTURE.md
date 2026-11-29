# GrowthPilot AI — Technical Architecture & BigQuery Strategy

> **Stack:** Python 3.11+ FastAPI Backend + DuckDB Local Analytical Engine + Google BigQuery Standard SQL Layer + React/Vite/TypeScript/Tailwind Frontend.

---

## 1. System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript SPA\n(5 Consolidated Views)"] <--> API["FastAPI Backend\n(/api/*)"]
    API --> SESSION["Anonymous Session Overlay Store\n(server-issued gp_session_id)"]
    API --> DET["Deterministic Engines\n(ICP, Media Calc, Stats, RICE, Validators)"]
    API --> AI["AI Service\n(ReplayProvider | AnthropicProvider)"]
    API --> SQL["Allowlisted SQL Runner\n(DuckDB Default | Optional BigQuery)"]
    SQL --> DDB[("DuckDB\ndata/meridian/meridian.duckdb")]
    SQL -. "Stage 4 Verified +\nOptional Service Account Proxy" .-> BQ[("Google BigQuery\ngrowthpilot_meridian")]
    AI --> TRACES[("Recorded AI Traces\ndata/recorded_traces/")]
```

---

## 2. Core Architectural Principles

1. **Deterministic Core, Bounded AI:**
   - All commercial rollups, funnel conversions, signed-to-live SLA durations, media-plan scenario calculations, statistical z-tests/CIs, RICE numeric scores, routing lookups, and distinct-account counts execute in deterministic Python or SQL.
   - AI executes strictly through typed JSON schemas (forced tool use) for synthesis, drafting, summarization, and classification, followed by deterministic citation/ID/leakage post-validation.
2. **Public Demo Safety (`DEMO_MODE=replay` by default):**
   - No visitor API key input exists anywhere in the UI or API.
   - Live LLM endpoints require `DEMO_MODE=live` and `ALLOW_LIVE_AI=true` on the server (never enabled on public deployments).
   - Every AI response carries explicit provenance metadata (`mode`, `model`, `recorded_at`, `trace_id`, `validation_warnings`).
3. **Visitor Session Isolation:**
   - Each visitor's first state-changing request gets an anonymous, **server-issued** 256-bit identifier (`secrets.token_urlsafe(32)`) in an HttpOnly, Secure, SameSite=Lax cookie. Client-chosen, unknown, or malformed identifiers are never adopted (no session fixation), and the `X-Session-Id` header is not accepted. The identifier never appears in response bodies.
   - Bounded in-memory `SessionStore`: ≤300 sessions (LRU eviction), 2 h idle and 8 h absolute TTL, a global cap of 60 new sessions per minute, 120 state-changing actions per minute per session, and bounded per-session collections. Reset deletes the old state and rotates the identifier. Read-only requests use the existing session if valid, or ephemeral defaults, and never allocate memory.
   - Request bodies over 64 KiB are rejected with 413 before buffering (Content-Length or streamed). Identifiers in paths are validated against real records. NaN/Infinity get a controlled 422. Security headers (CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`) are set, and interactive API docs are disabled when `PUBLIC_DEMO_LOCK` is on.
   - This is anonymous demo-state isolation, **not authentication or authorization**. Residual limits: state is lost on restart; a flood from many IPs can still exhaust the new-session budget and degrade availability (HTTP 429).
   - All mutations (ICP slider weights, outreach draft edits & approvals, campaign readiness checklist toggles, new feedback items, RICE edits, release briefing approvals) live strictly inside the visitor's session overlay without mutating baseline data or leaking to other visitors.
   - A `POST /api/session/reset` endpoint restores the session cleanly.
4. **Transparent Dual-Mode BigQuery Strategy:**
   - All 10 analytical queries are authored as canonical BigQuery Standard SQL in `sql/bigquery/`.
   - `scripts/load_bigquery.py` and `scripts/run_bigquery_queries.py` load the synthetic CSVs into Google BigQuery (compatible with Sandbox batch loading or billing-enabled free tier) with a hard `maximum_bytes_billed=50_000_000` (50 MB) cap and save verification metadata (`job_id`, `bytes_billed`, `sha256_hash`) into `data/bigquery_snapshots/verification_manifest.json`.
   - Public demo defaults to `ANALYTICS_BACKEND=duckdb` for zero billing risk and immunity to BigQuery Sandbox's 60-day table expiration, while transparently surfacing the exact BigQuery SQL, verification status, and engine badge in the UI SQL Inspector.
5. **Legacy Continuity:**
   - Existing `workflows/claude_client.py`, `workflows/feedback_triage.py`, `workflows/release_briefings.py`, `config/routing.json`, `sample_data/`, `examples/`, `process/launch-and-feedback-loop.md`, and `tests/test_render.py` remain untouched and passing.

---

## 3. REST API Contract Overview

| Endpoint Group | Routes | Notes |
|---|---|---|
| **Meta & Session** | `GET /api/health`, `GET /api/meta`, `POST /api/session/reset` | Returns active `demo_mode`, `analytics_backend`, historical vs. current BigQuery verification counts, and the session model (no session identifier). |
| **Command & Pipeline (View 1)** | `GET /api/dashboard/overview`, `GET /api/pipeline/intelligence`, `GET /api/sql/queries`, `GET /api/sql/queries/{query_id}` | Supports `vertical` and `quarter` filters; returns SQL text, provenance badge, and tabular results. |
| **Demand Gen (View 2)** | `GET /api/demand/accounts`, `PUT /api/demand/icp-weights`, `POST /api/demand/accounts/{account_id}/brief`, `POST /api/demand/outreach/{draft_id}/decision` | Deterministic ICP recalculation + cited AI account brief & outreach draft approval state machine (`draft` → `approved_for_export` / `rejected`). |
| **Media Planner & Launch (View 3)** | `GET /api/media/segments`, `POST /api/media/simulate`, `GET /api/campaigns/launches`, `PATCH /api/campaigns/{campaign_id}/assets/{asset_id}`, `POST /api/campaigns/{campaign_id}/blocker-summary` | Deterministic Low/Base/High scenario engine + interactive readiness checklist + AI blocker summary. |
| **Experiments (View 4)** | `GET /api/experiments` | Deterministic z-test (Fisher exact for small samples), Wilson per-arm CIs, Newcombe lift CI, single 6 pp planning MDE, fail-closed design allowlist, no interim verdicts for running tests. |
| **Product Intelligence (View 5)** | `GET /api/product/feedback`, `POST /api/product/feedback`, `GET /api/product/roadmap`, `PATCH /api/product/roadmap/{opp_id}`, `GET /api/product/releases`, `POST /api/product/releases/{release_id}/approve` | Evolved repo core: deterministic routing, distinct-account theme counts, `ESCALATE NOW`, revenue-linked RICE, and `DRAFT` release briefings. |

---

## 4. Production Deployment Architecture (Render Free Web Service)

> **Current deployment:** `49b4839` (Stage 6 remediation), manually deployed and regression-tested on 2026-11-29 (see [`EVALUATION_SUMMARY.md`](EVALUATION_SUMMARY.md) §7). Bullets below describe the deployment architecture; the cookie and isolation notes were re-verified on the new deployment.

- **Verified Public URL:** `https://growthpilot-ai-demo.onrender.com` (deployed from branch `feat/growthpilot-ai`, Docker image built cleanly on Render from commit `1ce38b5`).
- **Multi-Stage Container (`Dockerfile`):** Node 22 builds the Vite/React/TypeScript SPA (`frontend/dist`), copied into a non-root `python:3.12-slim` image with lean `backend/requirements-prod.txt` (`fastapi`, `uvicorn[standard]`, `pydantic`, `duckdb` — intentionally excluding Anthropic & BigQuery SDKs), pre-built read-only `meridian.duckdb` (`chmod 444`), dynamic `0.0.0.0:${PORT:-8000}` binding, `--workers 1 --limit-concurrency 64`, and `/api/health` check.
- **Locked Environment Configuration:** `PUBLIC_DEMO_LOCK=true`, `DEMO_MODE=replay`, `ALLOW_LIVE_AI=false`, `ANALYTICS_BACKEND=duckdb`, `COOKIE_SECURE=true`. Zero Anthropic or GCP credentials are provided to Render (`\$0.00` ongoing public-demo cloud/AI spend).
- **HTTPS Cookie & Isolation Behavior:** Verified live `Set-Cookie: gp_session_id=...; HttpOnly; Max-Age=7200; Path=/; SameSite=lax; Secure` and independent dual-session isolation over HTTPS.
- **Free-Tier Operational Characteristics:** Render Free provides 512 MB RAM and ~0.1 shared CPU, spins down after ~15 minutes of inactivity (~50–60s cold start on first wake; warm requests observed at ~660–820 ms), and resets ephemeral in-memory visitor sessions upon container restart while preserving read-only DuckDB data and recorded traces.

