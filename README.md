# GrowthPilot AI — Commercial Intelligence & Revenue Growth Platform

**An end-to-end AI-powered commercial growth platform for B2B travel media businesses—unifying SQL/BigQuery commercial analytics, evidence-grounded AI demand generation, transparent media planning, signed-to-live campaign activation, statistically guarded experimentation, and revenue-linked product prioritization.**

## Quick product preview

![Commercial command center from the corrected hosted deployment (synthetic data).](docs/screenshots/01_command_center.png)

*Commercial command center from the corrected hosted deployment (synthetic data).*

### Architecture at a glance

```mermaid
flowchart LR
    U["Commercial teams"] --> UI["React and TypeScript UI"]
    UI --> API["FastAPI backend"]
    API --> SQL["SQL analytics and deterministic engines"]
    SQL --> DB["Read-only DuckDB"]
    SQL -. "Verified query parity" .-> BQ["BigQuery Sandbox"]
    API --> AI["Claude workflows or recorded replay"]
    API --> R["Approval and session controls"]
```

*Public demo: local DuckDB analytics and recorded Claude traces; BigQuery is cloud verification evidence, not the default runtime.*


> **Live Public Demo:** **[https://growthpilot-ai-demo.onrender.com](https://growthpilot-ai-demo.onrender.com)** *(Hosted on Render Free Web Service — zero visitor API keys, read-only DuckDB + SHA-256-bound recorded Claude traces; allow ~50–60s cold start if waking from 15-min inactivity).*  
> **Synthetic Portfolio Project Disclosure:** GrowthPilot AI is an independent concept product built around **Meridian Travel Media (MTM)**, a fictional B2B travel commerce media network. All advertiser accounts, contacts, buying signals, pipeline deals, campaigns, experiments, and revenue figures are 100% synthetic (`seed=42`). No real advertisers, commercial pilot results, or realized business revenue are claimed. **Not affiliated with Hopper or any real advertiser.**  
> **Stage 6 Independent Review Remediation:** Corrected Q4 pipeline coverage, experiment statistics, forecast terminology, dashboard filtering, session security, and evaluation claims. The two corrected SQL queries (`01`, `09`) were **re-verified in BigQuery Sandbox** (separate Stage 6 evidence); the original Stage 4 cloud evidence is preserved unchanged. See [`docs/STAGE6_REMEDIATION.md`](docs/STAGE6_REMEDIATION.md) and [`docs/EVALUATION_ERRATA.md`](docs/EVALUATION_ERRATA.md).  
> **Legacy Foundation Preserved:** Evolved from the original Product Ops CLI project ("Brightline"), whose complete documentation, scripts, fixtures, and offline tests remain intact ([Legacy Brightline README](docs/LEGACY_BRIGHTLINE_README.md) · [Process Design](process/launch-and-feedback-loop.md)).

**Author & Product Owner:** Francesca Djoufack · [github.com/FrannyBrave](https://github.com/FrannyBrave)

---

## Product Preview


| AI Demand Gen & Recorded Claude Trace | BigQuery Standard SQL Inspector (10/10 currently verified) |
|---|---|
| ![AI Demand Generation](docs/screenshots/02_demand_gen_qualification.png) | ![SQL Inspector Drawer](docs/screenshots/07_sql_inspector_bigquery.png) |

*Screenshots captured on 2026-11-29 from the hosted corrected deployment (`49b4839`).*  
*Additional application screenshots available in [`docs/screenshots/`](docs/screenshots/): [Q4 Pipeline Coverage](docs/screenshots/08_q4_pipeline_coverage.png) · [Outreach Approval Gate](docs/screenshots/03_outreach_approval_gate.png) · [Media Planner](docs/screenshots/04_campaign_activation_media.png) · [Experimentation Lab](docs/screenshots/05_experimentation_lab.png) · [Product Intelligence](docs/screenshots/06_product_intelligence_rice.png).*

---

## Commercial Problem & Product Capabilities

B2B travel media teams monetizing high-intent first-party search and booking surfaces commonly lose high-margin advertising revenue across four handoff gaps: unprioritized outbound prospecting, opaque media proposals, slow signed-to-live campaign activation, and customer feedback disconnected from pipeline and spend.

Rather than fragmenting users across seven siloed pages or separate persona portals, **GrowthPilot AI consolidates the entire commercial loop into five role-aligned views**:

1. **Command & Pipeline Intelligence** *(Growth PMs, RevOps, Sales Leadership)* — Tracks delivered media revenue vs. target, Q4-closing pipeline coverage (vs. the full Q4 target and vs. the remaining Q4 gap), stage-to-stage conversion from `opportunity_stage_history`, stalled deals (>14 days), high-ROAS expansion candidates, and an inspectable **BigQuery Standard SQL Drawer**.
2. **AI Demand Generation Studio** *(Media AEs, Growth PMs)* — Pairs **deterministic, configurable ICP weighting** with **evidence-cited AI account research** (`[SIG-xxx]` inline citations), holds sparse-evidence accounts in Tier C (*"flag, don't guess"*), and enforces a **mandatory Human Approval Gate** (`Draft → Approved for Export / Rejected`; external transmission strictly disabled).
3. **Campaign Activation & Media Planner** *(Media AEs, Ad Ops Specialists)* — Combines a transparent **Media Planning Simulator** (Low/Base/High scenarios, CPC/CPA/ROAS formulas, inventory capacity capping, and non-guarantee disclosures) with a **Signed-to-Live Launch Workspace** exposing creative/pixel bottlenecks and Sales→Ad Ops handoff nudges.
4. **Growth Experimentation Lab** *(Growth PMs, RevOps)* — Runs deterministic two-proportion z-tests (Fisher exact when expected counts are small), Wilson intervals for each arm's rate, Newcombe intervals for the lift, and power checks against a single 6 pp planning MDE. `Scale` requires a completed randomized test that is both significant **and** adequately powered; observational, unsupported, and still-running tests are locked out of causal verdicts.
5. **Product Intelligence & Revenue Roadmap** *(Growth PMs, Product Ops, Ad Ops, Sales)* — Evolves the repository's original launch-and-feedback loop with deterministic product-area routing, code-computed distinct-account theme counts, `ESCALATE NOW` outage alerts, **revenue-linked RICE prioritization**, and `DRAFT` multi-team release briefings with internal-only non-leakage validation.

---

## Growth Product Management & Commercial Decisions

See the full 17-section case study in **[`docs/PRODUCT_CASE_STUDY_AND_LAUNCH.md`](docs/PRODUCT_CASE_STUDY_AND_LAUNCH.md)** and the 3–5 minute walkthrough in **[`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)**.

- **Target Personas & JTBD:** Primary MVP personas are **Growth Product Managers** and **Media Account Executives**; Secondary personas (**Ad Ops** and **RevOps/AMs**) share the same workspace; external advertisers are served via previewable Media Plan Briefs rather than a separate portal.
- **KPI Framework:** North Star = Delivered Media Revenue vs. Target (delivered spend is the revenue proxy); drivers span ICP qualification, Q4-closing pipeline coverage, stage dwell time, launched-campaign signed-to-live days (outstanding campaign ages shown alongside, because a launched-only average understates delay), budget realization, closed-loop ROAS, statistical power, and distinct-account revenue exposure.
- **Deterministic vs. AI Boundary:** All commercial math, SQL aggregations, ICP scores and tiers, media-plan formulas and brief text, statistics, RICE scores, routing lookups, and distinct-account counts are deterministic. Claude is used for structured account research and outreach drafts, feedback classification (evaluation only — the public app routes pre-labelled feedback), release briefings, and commercial recommendation prose, via forced tool use. Citation checks confirm `[SIG-xxx]` IDs exist; they do not verify the surrounding claims.
- **Key Tradeoffs:** Consolidated 7 proposed workflows into 5 views; prioritized pre-flight creative validation (`POPP-01`, RICE `12.15`, `\$1.61M` linked synthetic exposure) and self-serve pixel diagnostics (`POPP-02`, `\$2.41M` exposure — non-additive exposure, not incremental revenue) as hypotheses for the synthetic Hotel & Resort `18.3`-day signed-to-live bottleneck (a pattern designed into the synthetic data); enforced a locked public demo mode over visitor-supplied API keys.

---

## Technical Architecture & Public Demo Security

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind SPA\n(5 Consolidated Views)"] <--> API["FastAPI Backend (Python)\nPublic Demo Lock + Pydantic v2"]
    API --> SESS["Anonymous Session Store\n(server-issued gp_session_id · HttpOnly/SameSite/Secure)"]
    API --> DET["Deterministic Engines\n(ICP · Media Calc · Stats · RICE · Validators)"]
    API --> AI["Bounded AI Service\n(Replay Traces Default | Opt-in Live Claude)"]
    API --> SQL["Allowlisted SQL Runner\n(10 Canonical BigQuery Standard SQL Queries)"]
    SQL --> DDB[("Read-Only DuckDB\nPublic Demo Engine")]
    SQL -. "Sandbox Evidence: Stage 4 (8) +\nStage 6 re-verification (01, 09)" .-> BQ[("Google BigQuery Sandbox\ngrowthpilot_meridian")]
    AI --> TR[("Recorded Claude Traces\nSHA-256 Input-Bound (4 served)")]
```

- **Stack:** React 19 + TypeScript + Tailwind CSS (Vite), FastAPI + Pydantic v2, Python, DuckDB (local analytical engine), canonical Google BigQuery Standard SQL (`sql/bigquery/*.sql`), Anthropic Claude API (`max_retries=0`, cumulative usage ledger), and multi-stage `Dockerfile` + `render.yaml`.
- **Public Demo Security Lock:** Production container runs with `PUBLIC_DEMO_LOCK=true`, `DEMO_MODE=replay`, `ALLOW_LIVE_AI=false`, `ANALYTICS_BACKEND=duckdb`, `COOKIE_SECURE=true`, and **zero Anthropic or GCP credentials** (neither SDK is even installed in the lean public container image).
- **Trace Integrity:** Recorded Claude traces replay only when `input_sha256` matches; replayed responses report `this_request_api_cost_usd: 0` and label the one-time capture cost as historical.
- **Anonymous Session Isolation (not authentication):** Server-issued 256-bit session IDs (client-chosen or unknown IDs are never adopted), HttpOnly/Secure/SameSite=Lax cookie, 2 h idle / 8 h absolute TTL, ≤300 sessions, 60 new sessions/min global cap, 120 actions/min per session, reset rotates the ID. Read-only requests never allocate a session.
- **Resource & Input Protection:** 64 KiB request-body limit enforced before buffering (413), identifiers validated against real records, bounded per-session collections, NaN/Infinity rejected with 422, CSV formula characters neutralized, security headers (CSP, `X-Frame-Options`, `nosniff`), and interactive API docs disabled when locked. Residual limits: in-memory state on one free instance; a determined multi-IP flood can still degrade availability.

---

## Results & Evidence (What Is Measured, What Is Simulated)

All evidence below is reproducible offline at **\$0.00 cost** via `python -m evals.reproduce_evidence`. Four categories are kept separate:

1. **Implemented functionality** — the five views, deterministic engines, locked public demo.
2. **Measured technical results** — tests, SQL parity, hash checks, the historical Stage 4 evaluation.
3. **Simulated commercial analytics** — every revenue, pipeline, campaign, and experiment number comes from synthetic data designed for the scenario.
4. **Proposed real-world outcomes** — the pilot plan; nothing in it has been achieved.

### Warehouse, Commercial Math & Regression Verification
| Verification Area | Observed Result |
|---|---|
| Synthetic Commercial Dataset | **17 relational tables**, **2,282 rows** (`seed=42`) |
| Historical BigQuery Sandbox Execution (Stage 4) | **10/10 canonical queries executed** (`growthpilot_meridian`, US); `161,045 B` processed, **`367,001,600 B`** metered bytes billed (< `500 MB` aggregate limit; original `50 MB` cap rejections on 3 queries preserved alongside the authorized `70 MB` override). Job IDs in [`docs/BIGQUERY_VERIFICATION.md`](docs/BIGQUERY_VERIFICATION.md). |
| Stage 6 BigQuery Re-verification (corrected `01`, `09`) | Jobs `710712a8-bf71-406b-a778-c796888c43c1` and `e3c37336-76b8-4500-8d5d-4e3b2b154918`: 0 row differences vs. DuckDB, outputs match independent source-record recomputation. **83,886,080 B** additional metered bytes (≤ 100 MB authorization). Evidence: [`data/bigquery_revalidation/stage6/`](data/bigquery_revalidation/stage6/). |
| Current BigQuery Verification Status (runtime SQL + data hash check) | **10/10 current**: 8 by Stage 4 evidence, 2 by Stage 6 re-verification. Editing any query's SQL removes its verified badge. |
| Cumulative Verification Metered Bytes | **450,887,680 B** (367,001,600 Stage 4 + 83,886,080 Stage 6) — below the 500 MB lifetime authorization |
| BigQuery vs. DuckDB Parity | 0 row differences for the 10 Stage 4 query versions and the 2 Stage 6 corrected versions (`1e-4` tolerance; Stage 6 also 0 at `1e-9`) |
| Independent Commercial Math Checks | **9/9 PASS** (pure-Python recomputation from raw CSVs, incl. corrected Q4 coverage, forecast separation, and published statistical reference values) |
| Automated Regression Suites | **61 pytest tests pass** (15 `test_growthpilot.py` + 44 `test_stage6_remediation.py` + 2 legacy `test_render.py`) · legacy Brightline CLI tests · 9/9 independent math checks · 40/40 preserved-artifact hashes · BigQuery evidence consistency · `tsc` + `vite build` |
| Hosted Regression (deployed `49b4839`, 2026-11-29) | **40/40 non-disruptive API checks** (analytics, provenance, experiments, sessions, limits, headers, functional) + headless browser pass over all five views with 0 console errors — details in [`docs/EVALUATION_SUMMARY.md`](docs/EVALUATION_SUMMARY.md) §7 |
| Historical Claude API Usage Ledger | **40 / 200** Stage 4 attempts · **`\$0.4325 / \$5.00`** estimated historical spend · **\$0.00 ongoing public-demo API expenditure** |

### Frozen Held-Out v2 Live AI Evaluation (Stage 4, run once) — Corrected Reporting
*Historical scores are unchanged; this table reports them accurately. Full details and the post-hoc review: [`docs/EVALUATION_ERRATA.md`](docs/EVALUATION_ERRATA.md), [`evals/reviews/stage6_posthoc_assessment.json`](evals/reviews/stage6_posthoc_assessment.json). Calls did not set temperature, so the provider default applied.*

| Workflow | What Was Measured | Result | Interpretation |
|---|---|---|---|
| **Account tier** (Haiku 4.5, n = 10) | AI tier vs. **supplied deterministic tier** and vs. author label | AI = deterministic tier **10/10**; deterministic tier = label **10/10**; AI overrides **0** | The deterministic tier is in the input and the prompt says to align with it. This shows instruction-following, **not** independent AI qualification accuracy. |
| **Sparse evidence** (n = 2) | Tier C hold on zero-signal accounts | **2/2** | Forced by deterministic rule + prompt rule; a business-rule check. |
| **Signal citations** (n = 10) | `[SIG-xxx]` IDs exist on the account | **0** unknown IDs | ID/format check only — not fact verification. |
| **Outreach drafts** (n = 10) | Contact / company name present; no guarantee words; draft-only | **10/10** contact · **9/10** company (`HO-ACC-08` miss) | Outreach text was not saved, so these flags cannot be re-verified. |
| **Feedback product area** (n = 10, one batched call) | AI classification | **10/10** | Genuine model inference on 6 classes; routing is a lookup from area and is not counted separately. |
| **Feedback type** (n = 10) | AI classification | **9/10** | `HO-FB-06` predicted `bug` vs. label `other`. |
| **Escalation** (n = 10) | AI flag | **10/10** — **1 positive** case (found); always-“no” baseline = 9/10 | Includes `HO-FB-10` prompt-injection case. Tiny positive class. |
| **Clarification** (n = 10) | AI flag | **10/10** — **2 positive** cases (both found); always-“no” baseline = 8/10 | Tiny positive class. |
| **Release briefing** (Sonnet 4.5, 5 changes) | ID-based checks | 0 warnings; internal-only ID absent; missing info flagged | Output text not saved; leak check is ID-based only. |
| **Commercial recommendations** (n = 3) | Original keyword checks vs. Stage 6 post-hoc substantive review | **3/3 keyword checks** · **1/3 substantively grounded** | `HO-COM-01` invented thresholds (“48 hours”, “day 35”) and compared sales-stage dwell to a signed-to-live benchmark. `HO-COM-02` invented “20–30%” guidance and recommended the full \$120K although inventory caps spend at ~\$41.6K. |

### Evaluation Iteration Discipline
1. **Dev Run 1** caught `max_tokens=1600` truncation on `ACC-001`, booking-pixel area misrouting (`FB-M006`), over-clarification (`FB-M002`), and a missing `account_name` (`ACC-001`). The exact Dev Run 1 prompt text was not preserved (see errata).
2. **One prompt refinement (Dev Run 2)**, based on dev evidence only, raised dev feedback area & clarification accuracy from `6/7 → 7/7` and outreach guardrails from `4/5 → 5/5`.
3. **Frozen Held-Out v2** (dataset and scoring-script SHA-256 recorded in `evals/frozen_stage4_config.json`) was executed **once**. All labels are author-constructed and synthetic; results do not indicate production performance.

---

## Getting Started (Default Offline Mode — \$0.00 API / Cloud Cost)

All default commands below run completely offline with **zero API keys and zero cloud charges**:

```bash
# 1. Setup Python environment & install dependencies
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt

# 2. (Optional) Regenerate deterministic synthetic Meridian dataset & DuckDB
.venv/bin/python data/generate_synthetic_data.py

# 3. Build frontend & start local server (locked public demo mode)
npm install --prefix frontend
npm run build --prefix frontend
PUBLIC_DEMO_LOCK=true DEMO_MODE=replay ALLOW_LIVE_AI=false ANALYTICS_BACKEND=duckdb \
  .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
# Open http://127.0.0.1:8000  (COOKIE_SECURE defaults to true; browsers accept Secure cookies on localhost.
# For plain-HTTP access on any other host, set COOKIE_SECURE=false.)
```

### Offline Verification & Tests (\$0.00 Cost)
```bash
.venv/bin/python tests/test_render.py                      # Legacy Brightline CLI offline tests
.venv/bin/pytest -q tests/                                  # GrowthPilot + Stage 6 regression tests (also runs legacy tests)
.venv/bin/python -m evals.verify_commercial_math           # Independent pure-Python commercial & statistical checks
.venv/bin/python -m evals.verify_frozen_artifacts          # Byte-level integrity of preserved Stage 4 evidence
.venv/bin/python -m evals.reproduce_evidence               # Ledger, manifest, traces, current-vs-historical BigQuery status
.venv/bin/python -m evals.posthoc_stage6_assessment        # Stage 6 post-hoc evaluation review (prints; no writes)
.venv/bin/python -m evals.run_eval --mode replay --split heldout --out-dir /tmp/gp-eval   # Stage 3 regression suite
```

### Docker Build & Local Container Execution (\$0.00 Cost)
```bash
docker build -t growthpilot-ai-demo .
docker run --rm -p 8000:8000 -e COOKIE_SECURE=false growthpilot-ai-demo
# Health check: http://127.0.0.1:8000/api/health
```

### Credential-Gated Cloud & Live API Operations *(Opt-In Only)*
- **Independent BigQuery Sandbox Reproduction** *(Requires your own GCP Sandbox project + `gcloud auth application-default login`; no credit card required)*: see [`docs/BIGQUERY_VERIFICATION.md`](docs/BIGQUERY_VERIFICATION.md).
- **Live Claude Evaluation** *(Requires `ANTHROPIC_API_KEY` in gitignored `.env` and incurs Anthropic API charges; guarded by `\$5.00` estimated cap and `200`-attempt ledger)*: `python -m evals.run_stage4_live_eval --phase dev` (never enabled in public demo deployments).

---

## Repository Structure

| Path | Purpose |
|---|---|
| `backend/` | FastAPI app (`main.py`), deterministic engines (`engines/`), bounded AI & trace replay (`ai/`), allowlisted SQL runner (`analytics/`), isolated `session_store.py` |
| `frontend/` | React 19 + TypeScript + Tailwind SPA across 5 consolidated views + `SqlInspectorDrawer` |
| `sql/bigquery/` | 10 canonical BigQuery Standard SQL queries (`01`–`10`) |
| `data/` | Deterministic generator, 17 Meridian CSVs, historical BigQuery snapshots + manifest (unchanged), `sql_change_register.json` (Stage 6 SQL corrections), recorded Claude traces |
| `evals/` | Frozen Stage 4 configs/datasets/reports/ledger (unchanged), `frozen_artifact_hashes.json`, `scoring_v2.py` (corrected future scoring), `reviews/` (Stage 6 post-hoc assessment), verification scripts |
| `docs/` | [Stage 6 Remediation](docs/STAGE6_REMEDIATION.md), [Evaluation Errata](docs/EVALUATION_ERRATA.md), [BigQuery Revalidation Plan](docs/BIGQUERY_REVALIDATION_PLAN.md), [PRD](docs/PRD.md), [Data Model](docs/DATA_MODEL.md), [Architecture](docs/ARCHITECTURE.md), [Product Case Study](docs/PRODUCT_CASE_STUDY_AND_LAUNCH.md), [BigQuery Verification](docs/BIGQUERY_VERIFICATION.md), [Evaluation Summary](docs/EVALUATION_SUMMARY.md), [Demo Script](docs/DEMO_SCRIPT.md), [Legacy Brightline README](docs/LEGACY_BRIGHTLINE_README.md) |
| `workflows/`, `process/`, `sample_data/`, `examples/`, `tests/test_render.py` | Preserved original Brightline Product Ops CLI workflows, documentation, fixtures, and passing offline tests |

---

## Explicit Limitations

- **Synthetic Data & No Real Pilot:** All 45 advertisers, commercial metrics, and media forecasts are synthetic; no real advertisers, booked meetings, or measured revenue growth are claimed.
- **Author-Labeled, Small Benchmarks:** Held-out v2 labels reflect author judgment (no external expert validation); n = 10 per workflow with tiny positive classes for escalation (1) and clarification (2). Results do not generalize to production performance.
- **Statistics:** No multiple-comparison correction across the experiment registry; the sample-ratio check assumes 1:1 allocation; fixed-horizon tests only (no sequential correction).
- **BigQuery Billing Status:** Google Cloud billing is **disabled**. After the Stage 6 revalidation, the Product Owner ran `gcloud billing projects describe growthpilot-ai-demo` after the Stage 6 revalidation, and the Google Cloud CLI reported `billingEnabled: false` with an empty `billingAccountName`. (The automated review agent could not read billing state itself — the Cloud Billing API is not enabled, so its request returned HTTP 403 — and had relied on Sandbox characteristics until this confirmation.)
- **Media Forecasts:** Scenario projections reflect synthetic historical segment benchmarks and are explicitly **not guaranteed advertising outcomes**.
- **Public Demo Constraints:** Replay mode serves recorded historical Claude traces (`ACC-001`, `ACC-002`, `ACC-043`, `REL-2026-11`; the recorded feedback-triage trace is not served) where `input_sha256` matches, and deterministic grounded synthesis elsewhere; Render Free hosting spins down after ~15 minutes of inactivity (~60s cold start) and clears ephemeral in-memory visitor sessions on restart; BigQuery Sandbox verification tables expire after 60 days; enterprise SSO/RBAC and live CRM/ad-server integrations are out of MVP scope.
