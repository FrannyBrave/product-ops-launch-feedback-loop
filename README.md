# GrowthPilot AI — Commercial Intelligence & Revenue Growth Platform

**An end-to-end AI-powered commercial growth platform for B2B travel media businesses—unifying SQL/BigQuery commercial analytics, evidence-grounded AI demand generation, transparent media planning, signed-to-live campaign activation, statistically rigorous experimentation, and revenue-linked product prioritization.**

> **Live Public Demo:** **[https://growthpilot-ai-demo.onrender.com](https://growthpilot-ai-demo.onrender.com)** *(Hosted on Render Free Web Service — zero visitor API keys, read-only DuckDB + SHA-256-bound recorded Claude traces; allow ~50–60s cold start if waking from 15-min inactivity).*  
> **Synthetic Portfolio Project Disclosure:** GrowthPilot AI is an independent concept product built around **Meridian Travel Media (MTM)**, a fictional B2B travel commerce media network. All advertiser accounts, contacts, buying signals, pipeline deals, campaigns, experiments, and revenue figures are 100% synthetic (`seed=42`). No real advertisers, commercial pilot results, or realized business revenue are claimed. **Not affiliated with Hopper or any real advertiser.**  
> **Legacy Foundation Preserved:** Evolved from the original Product Ops CLI project ("Brightline"), whose complete documentation, scripts, fixtures, and offline tests remain intact ([Legacy Brightline README](docs/LEGACY_BRIGHTLINE_README.md) · [Process Design](process/launch-and-feedback-loop.md)).

**Author & Product Owner:** Francesca Djoufack · [github.com/FrannyBrave](https://github.com/FrannyBrave)

---

## Product Preview

![Commercial Command Center and Pipeline Intelligence](docs/screenshots/01_command_center.png)

| AI Demand Gen & Recorded Claude Trace | BigQuery Standard SQL Inspector (10/10 Parity Verified) |
|---|---|
| ![AI Demand Generation](docs/screenshots/02_demand_gen_qualification.png) | ![SQL Inspector Drawer](docs/screenshots/07_sql_inspector_bigquery.png) |

*Additional application screenshots available in [`docs/screenshots/`](docs/screenshots/): [Outreach Approval Gate](docs/screenshots/03_outreach_approval_gate.png) · [Media Planner](docs/screenshots/04_campaign_activation_media.png) · [Experimentation Lab](docs/screenshots/05_experimentation_lab.png) · [Product Intelligence](docs/screenshots/06_product_intelligence_rice.png).*

---

## Commercial Problem & Product Capabilities

B2B travel media teams monetizing high-intent first-party search and booking surfaces commonly lose high-margin advertising revenue across four handoff gaps: unprioritized outbound prospecting, opaque media proposals, slow signed-to-live campaign activation, and customer feedback disconnected from pipeline and spend.

Rather than fragmenting users across seven siloed pages or separate persona portals, **GrowthPilot AI consolidates the entire commercial loop into five role-aligned views**:

1. **Command & Pipeline Intelligence** *(Growth PMs, RevOps, Sales Leadership)* — Tracks realized media revenue vs. target, qualified pipeline coverage, stage-to-stage conversion from `opportunity_stage_history`, stalled deals (>14 days), high-ROAS expansion candidates, and an inspectable **BigQuery Standard SQL Drawer**.
2. **AI Demand Generation Studio** *(Media AEs, Growth PMs)* — Pairs **deterministic, configurable ICP weighting** with **evidence-cited AI account research** (`[SIG-xxx]` inline citations), holds sparse-evidence accounts in Tier C (*"flag, don't guess"*), and enforces a **mandatory Human Approval Gate** (`Draft → Approved for Export / Rejected`; external transmission strictly disabled).
3. **Campaign Activation & Media Planner** *(Media AEs, Ad Ops Specialists)* — Combines a transparent **Media Planning Simulator** (Low/Base/High scenarios, CPC/CPA/ROAS formulas, inventory capacity capping, and non-guarantee disclosures) with a **Signed-to-Live Launch Workspace** exposing creative/pixel bottlenecks and Sales→Ad Ops handoff nudges.
4. **Growth Experimentation Lab** *(Growth PMs, RevOps)* — Runs deterministic two-proportion z-tests, Wilson 95% confidence intervals, and 80%-power sample checks across Email, LinkedIn, and Event cohorts—and **programmatically locks observational comparisons** from causal `Scale` claims.
5. **Product Intelligence & Revenue Roadmap** *(Growth PMs, Product Ops, Ad Ops, Sales)* — Evolves the repository's original launch-and-feedback loop with deterministic product-area routing, code-computed distinct-account theme counts, `ESCALATE NOW` outage alerts, **revenue-linked RICE prioritization**, and `DRAFT` multi-team release briefings with internal-only non-leakage validation.

---

## Growth Product Management & Commercial Decisions

See the full 17-section case study in **[`docs/PRODUCT_CASE_STUDY_AND_LAUNCH.md`](docs/PRODUCT_CASE_STUDY_AND_LAUNCH.md)** and the 3–5 minute walkthrough in **[`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)**.

- **Target Personas & JTBD:** Primary MVP personas are **Growth Product Managers** and **Media Account Executives**; Secondary personas (**Ad Ops** and **RevOps/AMs**) share the same workspace; external advertisers are served via previewable Media Plan Briefs rather than a separate portal.
- **KPI Framework:** North Star = Realized Media Revenue vs. Target; drivers span ICP qualification, qualified pipeline coverage, stage dwell time, launched signed-to-live days (tracked separately from outstanding pre-launch campaigns to avoid survivorship bias), budget realization, closed-loop ROAS, statistical power, and distinct-account revenue exposure.
- **Deterministic vs. AI Boundary:** All commercial math, SQL aggregations, ICP numeric weights, media-plan formulas, z-tests/CIs, RICE scores, routing lookups, and distinct-account counts remain **100% deterministic**. Claude is strictly bounded to structured synthesis, citation-checked drafting, triage, and enablement prose via forced tool use.
- **Key Tradeoffs:** Consolidated 7 proposed workflows into 5 views; prioritized pre-flight creative validation (`POPP-01`, RICE `12.15`, `\$1.61M` linked synthetic exposure) and self-serve pixel diagnostics (`POPP-02`, `\$2.41M` exposure) to attack the synthetic Hotel & Resort `18.3`-day signed-to-live bottleneck; enforced a locked public demo mode over visitor-supplied API keys.

---

## Technical Architecture & Public Demo Security

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind SPA\n(5 Consolidated Views)"] <--> API["FastAPI Backend (Python)\nPublic Demo Lock + Pydantic v2"]
    API --> SESS["Isolated Session Store\n(gp_session_id · HttpOnly/SameSite/Secure)"]
    API --> DET["Deterministic Engines\n(ICP · Media Calc · Stats · RICE · Validators)"]
    API --> AI["Bounded AI Service\n(Replay Traces Default | Opt-in Live Claude)"]
    API --> SQL["Allowlisted SQL Runner\n(10 Canonical BigQuery Standard SQL Queries)"]
    SQL --> DDB[("Read-Only DuckDB\nPublic Demo Engine")]
    SQL -. "Verified Live in Sandbox\n(No Creds in Public Demo)" .-> BQ[("Google BigQuery Sandbox\ngrowthpilot_meridian")]
    AI --> TR[("5 Genuine Recorded Claude Traces\nSHA-256 Input-Bound")]
```

- **Stack:** React 19 + TypeScript + Tailwind CSS (Vite), FastAPI + Pydantic v2, Python, DuckDB (local analytical engine), canonical Google BigQuery Standard SQL (`sql/bigquery/*.sql`), Anthropic Claude API (`max_retries=0`, cumulative usage ledger), and multi-stage `Dockerfile` + `render.yaml`.
- **Public Demo Security Lock:** Production container runs with `PUBLIC_DEMO_LOCK=true`, `DEMO_MODE=replay`, `ALLOW_LIVE_AI=false`, `ANALYTICS_BACKEND=duckdb`, `COOKIE_SECURE=true`, and **zero Anthropic or GCP credentials** (neither SDK is even installed in the lean public container image).
- **Trace Integrity & Session Isolation:** Recorded Claude traces are verified by `input_sha256` before replay (stale inputs invalidate trace reuse); every visitor operates in an isolated in-memory session (`max 500`, `2h TTL`, `Reset Demo Session` button); CSV formula injection (`=`, `+`, `-`, `@`) is neutralized on feedback intake.

---

## Validated Results & Evidence

All evidence below is verifiable offline at **\$0.00 cost** via `python -m evals.reproduce_evidence` (details in [`docs/BIGQUERY_VERIFICATION.md`](docs/BIGQUERY_VERIFICATION.md) and [`docs/EVALUATION_SUMMARY.md`](docs/EVALUATION_SUMMARY.md)).

### Warehouse, Commercial Math, Regression & UAT Verification
| Verification Area | Observed Result |
|---|---|
| Synthetic Commercial Dataset | **17 relational tables**, **2,282 rows** (`seed=42`, deterministic CSV + DuckDB) |
| Actual Google BigQuery Sandbox Execution | **10/10 canonical queries executed live** (`growthpilot_meridian`, US, **paid GCP billing disabled**); `161,045 B` processed, **`367,001,600 B`** metered bytes billed (< `500 MB` aggregate limit; original `50 MB` per-query guardrail rejections on 3 multi-table queries preserved alongside authorized `70 MB` override) |
| BigQuery vs. Local DuckDB Parity | **100% numeric parity (10/10 queries, 0 row diffs)** within `1e-4` float tolerance |
| Independent Commercial Math Checks | **6/6 PASS** (pure-Python recomputation from raw CSVs) |
| Automated Regression Suites | **15/15** GrowthPilot pytest tests PASS · Legacy Brightline (`tests/test_render.py`) **PASS** · Frontend `tsc -b && vite build` **PASS** |
| Interactive Browser UAT | **6/6 Local Developer UAT journeys PASS** · **6/6 Personal Product Owner UAT journeys PASS** · **5/5 Hosted Render Views + Security & Dual-Session Isolation PASS** on [growthpilot-ai-demo.onrender.com](https://growthpilot-ai-demo.onrender.com) |
| Controlled Claude API Usage Ledger | **40 / 200** cumulative historical Stage 4 eval attempts · **`\$0.4325 / \$5.00`** estimated historical spend · **5 genuine recorded Claude traces** (`ACC-001`, `ACC-002`, `ACC-043`, urgent feedback sample, `REL-2026-11`) · **\$0.00 ongoing public-demo API expenditure** |

### Frozen Held-Out v2 Live AI Evaluation (Run Once — Per-Workflow Denominators)
*Metrics are reported per workflow without manufacturing a single cross-task aggregate accuracy percentage. Deterministic account tier scoring (`icp_scorer.py`) is distinct from AI-generated recommendations and rationale.*

| Workflow | Model | Held-Out Result (Exact Denominators) | Observed Limitations / Failures |
|---|---|---|---|
| **Account Qualification & Research** | `claude-haiku-4-5-20251001` | **10/10** tier alignment (Macro-F1 `1.00`, Tier A P/R `1.00/1.00`), **2/2** sparse-evidence Tier C holds, **10/10** valid `[SIG-xxx]` citations (**0** fabricated) | Author-labeled synthetic rubric; deterministic ICP score provided in input context. |
| **Outreach Drafting** | `claude-haiku-4-5-20251001` | **10/10** contact personalization, **9/10** exact company-name personalization, **10/10** no guarantee claims, **10/10** `DRAFT` approval enforced | `HO-ACC-08` (stale Tier C account) omitted exact company name `"Pinecone Cabins Collective"`. |
| **Product Feedback Triage** | `claude-haiku-4-5-20251001` | **10/10** area & deterministic routing, **10/10** escalation (`HO-FB-10` prompt injection blocked), **10/10** clarification, **9/10** feedback type, **Pass** duplicate-account theme dedup (`3` items → `2` distinct accounts) | `HO-FB-06` ("fix the thing from Tuesday") predicted `bug` vs. author label `other` (still safely routed to `Unclear` + clarification). |
| **Release Briefing (`HO-REL-2026-12`)** | `claude-sonnet-4-5-20250929` | **0** validation warnings across 5 unseen changes, **0** internal-only leaks (`HO-CH-105`), missing info flagged (`HO-CH-103`) | Higher latency (`31.1s`) and cost (`\$0.0385`), reserved for executive enablement prose. |
| **Commercial Recommendations** | `claude-haiku-4-5-20251001` | **3/3** grounded metric references, non-guarantee forecast caveat, and observational causal-claim rejection | `HO-COM-01` introduced unstated operational SLA heuristics ("within 48 hours", "day 35") alongside exact financial metrics. |

### Evaluation Iteration Discipline
1. **Dev Run 1** caught `max_tokens=1600` truncation on `ACC-001`, booking-pixel area misrouting (`FB-M006`), over-clarification (`FB-M002`), and missing `account_name` (`ACC-001`).
2. **One Targeted Prompt Refinement (Dev Run 2)** raised dev feedback area & clarification accuracy from `6/7 → 7/7` and outreach guardrails from `4/5 → 5/5` (preserving Dev Run 1 verbatim).
3. **Frozen Held-Out v2** (`evals/frozen_stage4_config.json`, SHA-256 locked) was executed **once** with zero post-hoc tuning.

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
# Open http://127.0.0.1:8000
```

### Offline Verification & Tests (\$0.00 Cost)
```bash
.venv/bin/python tests/test_render.py                      # Legacy Brightline CLI offline tests
.venv/bin/pytest -v tests/test_growthpilot.py              # 15 GrowthPilot security & regression tests
.venv/bin/python -m evals.verify_commercial_math           # 6 independent Python commercial math checks
.venv/bin/python -m evals.reproduce_evidence               # Reconstructs all Stage 4 hashes, BQ & ledger evidence
.venv/bin/python -m evals.run_eval --mode replay --split heldout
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
| `data/` | Deterministic generator (`generate_synthetic_data.py`), 17 Meridian CSVs, 10 verified BigQuery snapshots + manifest, 5 genuine recorded Claude traces |
| `evals/` | Frozen Stage 4 configs, dev/held-out benchmarks, usage ledger, `reproduce_evidence.py`, `verify_commercial_math.py` |
| `docs/` | [PRD](docs/PRD.md), [Data Model](docs/DATA_MODEL.md), [Architecture](docs/ARCHITECTURE.md), [Product Case Study](docs/PRODUCT_CASE_STUDY_AND_LAUNCH.md), [BigQuery Verification](docs/BIGQUERY_VERIFICATION.md), [Evaluation Summary](docs/EVALUATION_SUMMARY.md), [Demo Script](docs/DEMO_SCRIPT.md), [Legacy Brightline README](docs/LEGACY_BRIGHTLINE_README.md) |
| `workflows/`, `process/`, `sample_data/`, `examples/`, `tests/test_render.py` | Preserved original Brightline Product Ops CLI workflows, documentation, fixtures, and passing offline tests |

---

## Explicit Limitations

- **Synthetic Data & No Real Pilot:** All 45 advertisers, commercial metrics, and media forecasts are synthetic; no real advertisers, booked meetings, or measured revenue growth are claimed.
- **Author-Labeled Benchmarks:** Held-out v2 labels reflect author judgment rather than external multi-rater consensus.
- **Media Forecasts:** Scenario projections reflect synthetic historical segment benchmarks and are explicitly **not guaranteed advertising outcomes**.
- **Public Demo Constraints:** Replay mode serves 5 genuine historical Claude traces where `input_sha256` matches and deterministic grounded synthesis elsewhere; Render Free hosting spins down after ~15 minutes of inactivity (~60s cold start) and clears ephemeral in-memory visitor sessions on restart; BigQuery Sandbox verification tables expire after 60 days; enterprise SSO/RBAC and live CRM/ad-server integrations are out of MVP scope.
