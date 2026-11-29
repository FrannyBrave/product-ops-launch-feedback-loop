# GrowthPilot AI — Product Requirements Document (PRD)

> **Version:** 1.0 (Stage 2 Lock)  
> **Fictional Operating Company:** Meridian Travel Media (MTM) — a fictional B2B travel commerce media network (strictly synthetic; zero affiliation with Hopper or any real advertiser).  
> **Status:** Approved for Stage 3 Implementation (`feat/growthpilot-ai`).

---

## 1. Product Goal & Commercial Thesis

**GrowthPilot AI** unifies first-party travel demand analytics, evidence-grounded AI demand generation, transparent media planning, signed-to-live campaign activation, experimentation rigor, and revenue-linked product operations into one auditable workspace for a B2B travel media business.

### Core Commercial Problems Solved
1. **Unprioritized outbound prospecting:** Media AEs waste selling time manually researching seasonal travel demand and crafting generic cold outreach instead of targeting high-intent advertisers backed by concrete signals.
2. **Signed-to-live campaign activation drag:** After an Insertion Order (IO) is signed, missing creative assets, unverified conversion pixels, and fragmented Sales→Ad Ops handoffs delay launch dates and forfeit billable flight days.
3. **Opaque media proposals:** Advertisers hesitate to commit or expand budgets when impression/conversion estimates lack transparent benchmarks, assumptions, and uncertainty bounds.
4. **Disconnected growth experimentation & roadmap:** Outbound channel tests lack statistical rigor (risking false calls on underpowered or observational data), and advertiser/field feedback is disconnected from pipeline-at-risk and ARR.

---

## 2. Target Personas (Unified Workspace — No Separate Portals)

| Tier | Persona | Primary Jobs to Be Done | Primary Views |
|---|---|---|---|
| **Primary** | **Growth Product Manager** | Diagnose SQL funnel & activation bottlenecks; evaluate outbound channel experiments; triage feedback and prioritize revenue-linked roadmap via RICE; publish release briefings. | Views 1, 4, 5 |
| **Primary** | **Media Account Executive (AE)** | Configure ICP targeting; review evidence-cited account briefs; edit and approve AI-drafted outreach; build transparent advertiser media-plan proposals; hand off closed-won campaigns. | Views 1, 2, 3 |
| **Secondary** | **Ad Operations Specialist** | Track IO signed-to-live milestones; validate creative/tracking/inventory readiness; resolve launch blockers; consume product release briefings. | Views 3, 5 |
| **Secondary** | **RevOps / Account Manager** | Monitor quarterly target attainment, pipeline coverage, stalled opportunities, budget pacing, closed-loop ROAS, and high-ROAS expansion accounts. | Views 1, 3, 4 |
| **Indirect (Deferred Portal)** | **External Advertisers / Campaign Planners** | Consume exportable/previewable **Advertiser Media Plan Briefs** generated from View 3 (no external multi-tenant login portal in MVP). | Brief Export (View 3) |

---

## 3. Functional Requirements (5 Consolidated Views)

### View 1: Commercial Command & Pipeline Intelligence
- **KPI Strip (Deterministic SQL):** Delivered Media Revenue vs. Target, Q4-Closing Pipeline Coverage (vs. full Q4 target and vs. remaining Q4 gap), Win Rate, Median Won-Deal Sales Cycle (days) — all filtered by the selected vertical — and Average Signed-to-Live Days for launched campaigns, with outstanding campaign ages. *(Stage 6: Active Advertiser NRR was planned but not implemented.)*
- **Interactive Filtering:** Filter by vertical (`DMO`, `Hotel & Resort`, `Airline`, `Cruise & Mobility`, `Travel Fintech`) and quarter.
- **Pipeline Funnel & Velocity:** Stage-to-stage conversion counts and rates (`Prospecting → Qualified → Proposal → Negotiation → Closed Won`), median dwell time per stage, and Pipeline Velocity calculation.
- **Stalled Opportunity Queue:** Flags open deals with >14 days in current stage with deterministic revenue-at-risk sizing and evidence-grounded AI next-action recommendations.
- **Expansion Pool:** Surfaces active advertisers with closed-loop ROAS ≥ 3.5× and pacing ≥ 90% as expansion targets.
- **SQL / BigQuery Inspector Drawer:** Displays the exact canonical BigQuery Standard SQL query, active execution engine badge (`DuckDB Local SQL — Verified against BigQuery Standard SQL` vs. `Live Google BigQuery`), row count, and verification metadata.

### View 2: AI Demand Generation Studio
- **Configurable ICP Scorer (Deterministic):** Interactive sliders for Vertical Fit, Search Demand Spike, Budget Potential, and Signal Recency that recalculate account ICP scores and Tier A/B/C ranks in real time (stored per visitor session).
- **Evidence-Grounded Account Research Brief (AI + Validator):** Synthesizes supplied account profile, first-party search growth, and buying signals with mandatory inline `[SIG-xxx]` citations; explicitly outputs `Not in supplied evidence` for missing fields.
- **Outreach Personalization & Follow-Up (AI + Human Approval Gate):** Generates Email and LinkedIn drafts plus recommended follow-up cadence grounded strictly in cited signals.
- **Mandatory Human Approval Workflow:** Every draft begins in `draft` state (`DRAFT` banner visible). Users can edit copy and transition state to `approved_for_export` or `rejected` within their isolated session. External transmission is strictly non-existent.

### View 3: Campaign Activation & Media Planner
- **Tab A — Media Planning & Scenario Simulator:**
  - Select target `audience_segment`, campaign budget (`$10,000`–`$500,000`), flight weeks, and placement mix (`App Native Search`, `Partner Booking Confirmation`, `Destination Takeover`).
  - Deterministic calculator computes Low / Base / High scenarios for Impressions, Clicks, Attributed Bookings, Effective CPM, CPA, and scenario ROAS on deliverable (inventory-capped) spend, using historical segment benchmarks; requested, deliverable, and unspendable budget are shown separately.
  - Displays transparent formula breakdown, explicit forecast assumptions, and a mandatory **non-guarantee disclaimer** (*"Simulated scenario estimate based on synthetic historical benchmarks — not a guaranteed advertising outcome"*).
  - Generates a previewable/copyable **Advertiser-Facing Media Plan Brief** (AI executive narrative strictly validated against calculated numbers).
- **Tab B — Signed-to-Live Launch Workspace:**
  - Tracks campaigns across `IO Signed → Sales Handoff → Assets & Tracking → Trafficked → Live`.
  - Displays deterministic readiness validation (`creative_spec`, `tracking_pixel`, `landing_url`, `brand_approval`) with session-scoped interactive checklist toggles that immediately recalculate readiness status and launch risk.
  - Bottleneck summary chart by vertical and blocker type + AI launch blocker summary & Sales→Ad Ops handoff nudge.

### View 4: Growth Experimentation Lab
- **Experiment Registry:** Covers Email, LinkedIn, and Event channels across randomized and observational designs.
- **Deterministic Statistical Engine:** Computes conversion rates, absolute/relative lift, Wilson 95% confidence intervals, two-proportion z-test p-value, statistical power / sample-size adequacy check.
- **Causal Inference Guardrail:** Experiments marked `design_type="observational"` (e.g., Event booth comparisons) display an explicit causal lock banner prohibiting causal lift claims and blocking `Scale` recommendations without a randomized follow-up.
- **Decision Support:** Structured **Scale / Iterate / Stop** verdicts, plus locked states for observational/unsupported designs and running tests. Scale requires a completed randomized test that is significant **and** meets the planned sample size (6 pp MDE, 80% power).

### View 5: Product Intelligence & Revenue Roadmap *(Evolved Repo Core)*
- **Feedback Triage & Theme Detection:** Preserves the repository's core triage workflow (`bug`, `feature_request`, `question`, `other`), deterministic product-area routing, code-computed distinct-account theme counts, `ESCALATE NOW` outage alerting (never hidden even if `needs_clarification=true`), and clarifying questions. Visitors can submit a new session-local feedback item to see deterministic routing & validation in action.
- **Revenue-Linked RICE Roadmap:** Joins recurring themes to affected accounts' open pipeline + dataset-window (Feb–Nov 2026) delivered spend (non-additive exposure, not incremental impact); supports session-scoped RICE editing (`Reach`, `Impact`, `Confidence`, `Effort`) with deterministic score recomputation.
- **Release Briefings & Sales Enablement:** Generates `DRAFT` advertiser release notes, Sales talking points, Ad Ops / Support / Account Management briefings, `needs_info` gap tables, and deterministic validation warnings (unknown IDs, missing items, internal-only leakage) with session approval toggles.

---

## 4. Non-Functional & Public Demo Requirements

1. **Zero Visitor API Keys:** Public deployment runs strictly in `DEMO_MODE=replay` with recorded traces and deterministic engines; server rejects live LLM calls unless `ALLOW_LIVE_AI=true` is explicitly configured locally.
2. **Session Isolation:** Every visitor receives an isolated anonymous session cookie (`gp_session_id`) with bounded memory/TTL and a one-click **Reset Demo Session** button.
3. **Explicit Provenance Labeling:** Every data panel and AI card displays its exact provenance (`Deterministic SQL`, `Recorded AI Trace`, `Simulated Forecast`, `Synthetic Meridian Data`).
4. **Legacy Compatibility:** Existing Brightline CLI scripts (`workflows/release_briefings.py`, `workflows/feedback_triage.py`) and offline tests (`tests/test_render.py`) remain intact and passing.
