# GrowthPilot AI — Growth Product Management Case Study & Proposed Launch Strategy

> **Author / Product Owner:** Francesca Djoufack  
> **Fictional Operating Business:** Meridian Travel Media (MTM) — a fictional B2B travel commerce media network.  
> **Disclosure:** All commercial figures, advertiser accounts, campaign metrics, and revenue exposure numbers in this case study are derived from a deterministic synthetic dataset (`seed=42`, 17 relational tables, 2,282 rows). No real-world advertiser adoption, booked meetings, or realized revenue impact is claimed. Not affiliated with Hopper or any real advertiser.

---

## 1. Executive Summary

**GrowthPilot AI** transforms a standalone Product Operations CLI project (fictional lending SaaS "Brightline") into an end-to-end **Commercial Intelligence & Revenue Growth Platform** designed for B2B travel retail media networks. Across five consolidated application views—**Command & Pipeline**, **AI Demand Gen Studio**, **Campaign Activation & Media Planner**, **Growth Experimentation Lab**, and **Product Intelligence & Revenue Roadmap**—the platform links first-party travel search intent, evidence-grounded AI demand generation, transparent scenario forecasting, signed-to-live launch velocity, statistically rigorous channel experimentation, and revenue-linked roadmap prioritization.

Rather than relying on unchecked LLM generation, GrowthPilot AI enforces a strict **Deterministic Core + Bounded AI** architecture: every commercial calculation, SQL rollup, media-plan formula, statistical test, and RICE score executes deterministically (verified across 10 canonical BigQuery Standard SQL queries with 100% DuckDB parity and 6/6 independent Python checks), while Claude operates inside strict structured schemas with citation checks, mandatory human approval, and a \$0.4325 total Stage 4 live evaluation footprint.

---

## 2. Commercial Problem and Supporting Research

### Published Industry Context
- **Retail & Travel Media Economics:** Retail and travel media networks monetize existing high-intent search and booking surfaces through advertising, typically at higher margin than the core transaction business. *(Stage 6: specific market-size, growth-rate, and margin figures were removed because no source was cited. Add them back only with citations.)*
- **Structural Operational Bottlenecks (author's working hypotheses, not a cited study):** Three commercial friction points are commonly described for travel media operators:
  1. **Signal-to-Outreach Gap:** Travel demand shifts rapidly by route and booking window, making unprioritized cold outreach inefficient.
  2. **Signed-to-Live Drag:** Incomplete Sales→Ad Ops handoffs (creative sizing mismatches, unverified checkout conversion pixels) delay campaign launches and forfeit billable flight days.
  3. **Attribution & Planning Opacity:** Enterprise travel advertisers demand transparent benchmark assumptions and closed-loop ROAS proof before expanding budgets.

### Product Assumptions (Explicitly Unvalidated Hypotheses)
- *No customer interviews were conducted or fabricated for this concept project.* The product assumes that consolidating demand-gen research, pipeline diagnostics, media planning, launch readiness, experimentation, and feedback-to-roadmap workflows into a single workspace reduces cross-team handoff latency and aligns Product backlogs with commercial revenue leaks.

---

## 3. Target Personas and Jobs to Be Done

| Tier | Persona | Core Job to Be Done | Primary Workspace Views |
|---|---|---|---|
| **Primary** | **Growth Product Manager** | Diagnose funnel & launch bottlenecks via SQL, enforce statistical rigor on channel experiments, and prioritize roadmap bets linked to distinct-account revenue exposure. | Command & Pipeline, Experimentation Lab, Product Intelligence |
| **Primary** | **Media Account Executive (AE)** | Prioritize high-intent travel advertisers, synthesize signal-backed account briefs, review/approve personalized outreach drafts, and build transparent media scenarios. | Command & Pipeline, AI Demand Gen Studio, Media Planner |
| **Secondary** | **Ad Operations Specialist** | Track signed-to-live launch milestones, resolve creative/pixel blockers, and consume accurate release briefings. | Signed-to-Live Workspace, Release Briefings |
| **Secondary** | **RevOps / Account Manager** | Monitor quarterly target attainment, stalled deals, budget pacing, and high-ROAS expansion accounts. | Command & Pipeline, Experimentation Lab |
| **Indirect (Deferred Portal)** | **External Advertisers** | Review transparent Low/Base/High media scenarios before signing IOs (served via previewable briefs in MVP—no external multi-tenant portal). | Media Plan Brief Preview |

---

## 4. Current-State Commercial Workflow (Pre-GrowthPilot)

In a typical mid-scale B2B travel media organization, commercial execution is fragmented across disconnected silos:
1. Reps manually scan spreadsheets and news alerts to pick outbound accounts, producing inconsistent cold outreach without verifiable first-party demand citations.
2. Media proposals live in ad-hoc slide decks with opaque impression guesses and no inventory capacity check.
3. Closed-won IOs are emailed to Ad Ops with missing mobile banner specs or untested booking pixels, stalling live launch dates.
4. Channel experiments (Email, LinkedIn, Events) are judged on raw conversion percentages without confidence intervals, power checks, or separation between randomized tests and observational attendance comparisons.
5. Advertiser feedback is scattered across Slack and support tickets, disconnected from open pipeline and active advertiser spend.

---

## 5. Growth Opportunities and Proposed Value Proposition

GrowthPilot AI targets three commercial levers in a single unified workflow:
1. **Top-of-Funnel Acquisition Efficiency:** Match deterministic first-party travel search spikes (`search_booking_demand`) with grounded account signals (`buying_signals`) and human-approved, citation-checked outreach drafts.
2. **IO-to-Live Revenue Velocity:** Expose signed-to-live delays by vertical and blocker type so Sales and Ad Ops resolve creative and pixel gaps before target launch dates.
3. **Expansion & Revenue-Linked Product Velocity:** Surface high-ROAS, high-pacing advertisers for budget expansion while tying recurring advertiser feedback directly to distinct-account revenue exposure and RICE scoring.

---

## 6. Product Strategy and Success Metrics

- **North Star Metric:** Realized Media Revenue vs. Quarterly Target (`SUM(campaign_delivery_daily.spend_usd) / SUM(revenue_targets.target_revenue_usd)`).
- **Commercial Driver Tree:**
  - *Demand Gen:* ICP Tier A Qualification Rate, Signal-to-Meeting Conversion, Channel Reply/Meeting Rate.
  - *Pipeline:* Qualified Pipeline Coverage Ratio, Stage-to-Stage Conversion (`opportunity_stage_history`), Median Sales Cycle, Stalled Deal Exposure (>14d).
  - *Activation:* Median/Average Signed-to-Live Days (launched cohort, reported separately from outstanding pre-launch campaigns to prevent survivorship bias), On-Time Launch Rate.
  - *Media & Expansion:* Budget Realization Rate, Closed-Loop ROAS, Advertiser Expansion Headroom.
  - *Experimentation:* Two-proportion z-test p-value, Wilson 95% CIs, 80%-power sample adequacy, observational causal-lock adherence.
  - *Product Ops:* Routing Accuracy, Distinct-Account Theme Exposure, `ESCALATE NOW` Outage Response, Internal-Only Non-Leakage.

---

## 7. MVP Prioritization and Key Tradeoffs

1. **Consolidated 7 Proposed Workflows → 5 Cohesive Views:** Merged *Commercial Dashboard + Sales Pipeline* into **Command & Pipeline**, and *Media Planning + Campaign Launch* into **Campaigns & Media**. *Tradeoff:* Slightly denser pages in exchange for eliminating duplicate filters and mirroring the real pre-sale → post-sale handoff.
2. **Single Internal Workspace Over Multi-Portal Architecture:** Served external advertisers via previewable/exportable Media Plan Briefs rather than building a separate multi-tenant advertiser login portal.
3. **Preserved Original Brightline CLI Core:** Retained `workflows/`, `process/`, `sample_data/`, `examples/`, and `tests/test_render.py` intact so prior Product Ops history and offline tests remain unbroken.
4. **Locked Public Demo Over Live Visitor API Keys:** Enforced `PUBLIC_DEMO_LOCK=true` + SHA-256-bound recorded Claude traces + DuckDB local SQL in public deployment, trading arbitrary live visitor LLM generation for \$0 hosting/API risk and 100% reproducible evidence.

---

## 8. Commercial Data Model and Analytics Strategy

- **17 Coherent Relational Tables (`2,282` deterministic rows, `seed=42`):** Spanning accounts, contacts, buying signals, outreach, meetings, opportunities, stage history, revenue targets, audience segments, 12-month search/booking demand, campaigns, creative/pixel asset requirements, launch events, weekly campaign delivery, growth experiments, product opportunities, and customer feedback.
- **Dual-Engine SQL Architecture:** Authoritative **10 canonical BigQuery Standard SQL queries** (`sql/bigquery/01–10`) loaded with explicit schemas and verified live in Google BigQuery Sandbox (`10/10` parity against local DuckDB, `367,001,600 B` metered billed < `500 MB` aggregate limit, Cloud Billing disabled). See [`docs/BIGQUERY_VERIFICATION.md`](BIGQUERY_VERIFICATION.md).

---

## 9. AI Feasibility and Implementation Decisions

- **Strictly Deterministic (Zero AI):** All SQL metrics, ICP numeric weights/tier thresholds, media-plan scenario formulas/CPC/CPA/ROAS/inventory caps, z-tests/Wilson CIs/causal locks, RICE math, routing table lookups, distinct-account theme counts, and post-generation citation/leakage validators.
- **Bounded Structured AI (Forced Tool Use + Post-Validation):**
  - `claude-haiku-4-5-20251001` (`\$1/\$5` per MTok) for account research synthesis, signal-cited outreach drafting, multi-area feedback triage, and commercial metric recommendations (~`\$0.003–\$0.010`/call).
  - `claude-sonnet-4-5-20250929` (`\$3/\$15` per MTok) selectively for multi-audience Release & Sales Enablement briefings (~`\$0.038–\$0.045`/call) where narrative precision across Sales, Ad Ops, Support, and Advertisers justifies higher cost.

---

## 10. Evidence-Supported Findings from Synthetic Meridian Dataset & 11. Commercial Product Decisions

Every decision below explicitly separates synthetic evidence from proposed real-world interventions:

### Decision 1 — Attack Hotel & Resort Signed-to-Live Drag (`POPP-01` & `POPP-02`)
- **Observed Synthetic Evidence:** Hotel & Resort campaigns average **18.3 signed-to-live days** (`0%` on-time launch rate across 13 launched campaigns, `5` outstanding pre-launch campaigns with `\$559,145` booked budget at risk) vs. **8.1 days** (`100%` on-time) for Airlines, accompanied by `18` creative spec issues and `18` tracking pixel issues. In Product Intelligence, `POPP-01` (Creative Spec Validator & Pacing Alerts) ties to **6 distinct accounts** (`7` mentions, `\$1.61M` revenue exposure, RICE `12.15`) and `POPP-02` (Self-Serve Pixel Diagnostics Sandbox) ties to **5 distinct accounts** (`\$2.41M` exposure, RICE `8.16`).
- **Interpretation:** In the synthetic model, which was generated to contain this pattern, pre-launch creative spec mismatches and checkout pixel QA are the main activation drag for Hotel & Resort. The `\$1.61M`/`\$2.41M` figures are **exposure** (open pipeline + dataset-window spend of linked accounts): they are not additive across opportunities and are not estimates of revenue the features would generate. The 18.3-day average covers **launched** campaigns only; the 5 outstanding Hotel campaigns are still accruing days, so the true average delay is higher.
- **Proposed Product Intervention:** Prioritize `POPP-01` (Q1) followed immediately by `POPP-02` (Q1/Q2) above lower-exposure backlog items such as multi-currency billing (`POPP-05`).
- **Expected Commercial Mechanism:** Catching missing creative dimensions at Sales handoff and allowing advertiser engineers to self-test conversion pixels reduces rework cycles and recovers billable flight days.
- **Metric to Monitor:** Median Hotel & Resort signed-to-live days, On-Time Launch Rate, and creative/pixel rejection rate per IO.
- **Assumptions Requiring Real-World Validation:** Whether real agency partners adopt pre-flight spec checkers and whether pixel QA wait time (rather than internal brand legal review) is the true critical-path bottleneck.

### Decision 2 — Target Untapped First-Party Demand with Signal-Cited Outbound (`ACC-001..006`)
- **Observed Synthetic Evidence:** Six Tier A prospect accounts (e.g., Visit Cascadia Tourism, Solstice Resorts Group, Alpenglow Mountain Destinations) align with segments exhibiting **38%–44% YoY first-party search growth** and high-strength buying signals yet `$0` realized spend. Meanwhile, `EXP-001` (randomized email with first-party search spike hook) showed a statistically significant `+6.0 pp` reply lift (`13.0%` vs `7.1%`, `p=0.0093`, 95% CI for the lift `[+1.5, +10.6] pp`). Its 340/arm sample is **below the planned 394/arm** (80% power, 6 pp MDE), so the verdict is **Iterate — replicate before scaling**. `EXP-003` (15% generic discount) showed statistically significant negative lift (`p = 0.020` → **Stop**).
- **Interpretation (directional):** The synthetic tests suggest intent-backed personalization may outperform price discounting. The positive results come from underpowered tests and an 8-experiment registry with no multiple-comparison correction, so this is a hypothesis to replicate, not a validated playbook.
- **Proposed Product Intervention:** Standardize signal-cited email/LinkedIn draft workflows in AI Demand Gen Studio (with human approval) and deprecate discount-led outbound sequences; enforce "flag, don't guess" hold drafts on sparse-evidence Tier C accounts (`ACC-043..045`).
- **Expected Commercial Mechanism:** Higher buyer relevance improves reply-to-meeting conversion without eroding CPM yield.
- **Metric to Monitor:** Qualified meeting rate per 100 Tier A accounts touched, AE draft approval rate, and average realized eCPM on new logos.
- **Assumptions Requiring Real-World Validation:** Whether real prospects respond to first-party search trend citations at similar lift rates and whether AEs edit/approve drafts faster than writing manually.

### Decision 3 — Unblock Stalled Mid-Funnel Deals (`\$1.02M`) & Capture High-ROAS Expansion (`\$204K` Near-Term Sizing)
- **Observed Synthetic Evidence:** Seven open opportunities totaling **\$1,016,000** have dwelt >14 days in Proposal/Negotiation/Qualified (`17–28` days), while five active advertisers (`AeroNova Airlines`, `Visit Emerald Coast DMO`, `Harborline Cruises`, `Azure Bay Resorts`, `CompassPay Travel Rewards`) achieved **4.95×–6.15× closed-loop ROAS** and **89.9%–97.8% budget realization**, representing `\$204,172` of **illustrative** expansion sizing (a planning assumption of 30% capture of headroom, where headroom = annual media potential minus dataset-window delivered spend; not a forecast). The `\$1.02M` stalled amount is bookings value, not revenue. In addition, only `\$340K` of the `\$1.86M` qualified pipeline is expected to close in Q4 2026: Q4 coverage is `0.15x` the Q4 target and `0.21x` the remaining Q4 gap.
- **Interpretation:** Two distinct revenue-acceleration plays exist: closing stalled new-logo deals via transparent Low/Base/High media scenarios (`POPP-03`) and proactively pitching Q1 expansion IOs to proven high-ROAS accounts.
- **Proposed Product Intervention:** Equip AEs with shareable transparent media scenario briefs (`POPP-03`, RICE `9.0`) displaying explicit inventory caps and non-guarantee disclosures, and trigger automated AM expansion reviews whenever active accounts cross `3.5×` ROAS and `85%` pacing.
- **Expected Commercial Mechanism:** Transparent benchmark scenarios lower buyer perception of risk in Proposal stage; timely expansion pitches convert proven ROAS into repeat quarterly budgets.
- **Metric to Monitor:** Proposal-to-Closed-Won conversion rate, stalled deal rate (>14d), and Advertiser Net Revenue Retention (NRR).
- **Assumptions Requiring Real-World Validation:** Whether stalled deals are genuinely blocked by forecast transparency versus procurement/budget freezes, and whether high-ROAS advertisers have incremental unallocated budget.

---

## 12. Growth Experimentation Methodology

- Every channel experiment is classified explicitly as **`randomized`** or **`observational`**.
- Deterministic statistical engine computes Wilson 95% intervals for **each arm's rate**, a Newcombe 95% interval for the **lift** (treatment − control), two-sided pooled z-tests (Fisher exact when any expected cell count is < 5), and 80%-power sample adequacy against a single **6 pp planning MDE**, with no caps.
- **Verdict rules:** `Scale` needs a completed randomized test that is significant **and** adequately powered. Significant-but-underpowered → `Iterate (replicate)`. Running tests get no interim verdict. Unknown designs fail closed. In the synthetic registry: 0 Scale, 3 significant-but-underpowered (`EXP-001`, `EXP-005`, `EXP-008`), 1 Stop (`EXP-003`), 2 running (`EXP-002`, `EXP-006`), 2 observational locks.
- **Documented limitations:** no multiple-comparison correction; sample-ratio check assumes 1:1 allocation; fixed-horizon tests only (no sequential correction).
- **Causal Inference Guardrail:** Observational comparisons (`EXP-004` TravelTech Summit booth scans, `EXP-007` Hospitality Dinner attendees) are programmatically locked from `Scale` recommendations regardless of raw conversion gap (`+12.7 pp` / `+16.2 pp`) due to self-selection bias; the platform requires a randomized follow-up test before budget scaling.
- **Inconclusive Discipline:** Running, underpowered tests (`EXP-002`, `n=85/88`, interim `p=0.4591`, lift 95% CI `[-5.7 pp, +12.1 pp]`) receive no verdict, plus an explicit power note (`Need ~394/arm`).

---

## 13. AI Evaluation Findings and Product Refinements

- **Controlled Stage 4 Pipeline:** Ran Dev Run 1 → 1 targeted prompt refinement (Dev Run 2, fixing `max_tokens` truncation, area boundaries for pixel vs. creative feedback, over-clarification, and exact company-name inclusion) → froze SHA-256 hashes → ran fresh unseen Held-Out v2 **once** (total spend `\$0.4325` across 40 cumulative attempts).
- **Held-Out Results Summary (corrected interpretation):**
  - AI tier agreed with the **supplied deterministic tier** 10/10. The prompt instructs alignment, so this is not independent qualification accuracy.
  - `2/2` sparse-evidence holds (a business rule); `0` unknown `[SIG-xxx]` IDs (an ID check, not fact verification).
  - `10/10` contact and `9/10` company-name personalization (not re-verifiable: text not saved).
  - Feedback: product area `10/10` (genuine inference; routing is a lookup and not counted separately); escalation `10/10` with only **1** positive case; clarification `10/10` with **2** positive cases; type `9/10`.
  - Release: `0` ID-based leaks.
  - Commercial recommendations: **3/3 original keyword checks but 1/3 substantively grounded** on post-hoc review.
  - Historical calls used the provider-default temperature. See [`EVALUATION_ERRATA.md`](EVALUATION_ERRATA.md).

---

## 14. Developer and Product Owner UAT

- **Interactive Developer UAT (Real Browser):** **6/6 Journeys PASSED** (A–F across all five views, SQL Inspector, two-session isolation, SQL injection rejection, and session reset; post-UAT banner polish applied so approved drafts visually transition to green).
- **Personal Product Owner UAT:** **6/6 PASSED** across Command Center & Pipeline, AI Demand Generation, Campaign & Media Planning, Growth Experimentation Lab, Product Intelligence, and Public Demo & Session Isolation.

---

## 15. Proposed 30-Day Commercial Pilot and Adoption Strategy *(Hypothetical — Proposed Targets, Not Achieved)*

> **Note:** The following pilot plan is a **proposed launch design**. All targets and anticipated outcomes are hypotheses to be tested, not achieved results.

- **Participants & Ownership:**
  - *Pilot Sponsor:* Head of Commercial Growth / Media Sales Director.
  - *Product Owner:* Growth Product Manager (owns metrics, weekly triage, and experiment readouts).
  - *Active Pilot Cohort:* 4 Media AEs (2 Hotel/DMO pod, 2 Airline/Fintech pod), 2 Ad Ops Specialists, 1 RevOps Analyst.
- **Week 0 (Baseline Measurement):** Capture trailing 90-day baselines for AE account-research prep minutes/account, outbound reply/meeting rates, median signed-to-live days by vertical, and creative/pixel rejection rates.
- **Week 1 (Workflow Onboarding & Shadow Mode):** Load real sanitized CRM/campaign exports into a secured staging warehouse; run shadow-mode ICP scoring and human-reviewed outreach drafts alongside existing AE workflow; train Ad Ops on Signed-to-Live readiness checklist.
- **Weeks 2–4 (Controlled Pilot Execution):**
  - *Outbound A/B Test:* Randomly assign eligible Tier A/B outbound accounts 1:1 to GrowthPilot signal-cited drafts (human-approved) vs. existing AE templates. Pre-register the primary metric (qualified meeting rate) and a planning MDE, and size the test from them (e.g. ~394/arm for a 6 pp MDE at a ~7% baseline, 80% power). If that sample is not reachable within the pilot window, treat the readout as **directional only**.
  - *Activation Workflow:* Enforce the 4-item readiness checklist on 100% of newly closed-won pilot IOs.
  - *Weekly Feedback Cadence:* 20-minute Friday async pulse + intake submissions routed through View 5.
- **Proposed Success & Go/No-Go Criteria (Hypothetical Targets):**
  - *Go (Scale to Full Org):* ≥75% weekly active pilot usage, ≥70% AE outreach draft approval rate without major rewrite, zero unapproved/hallucinated external claims, meeting rate not significantly worse than control (pre-registered non-inferiority margin) — a "Scale" claim about lift needs an adequately powered significant result, and ≥20% reduction in missing-asset handoffs on pilot IOs.
  - *Iterate:* Strong workflow adoption but <60% draft approval or unresolved CRM sync friction.
  - *No-Go / Pause:* Any factual hallucination reaching a prospect, net increase in AE prep time, or negative conversion impact (`p < 0.05`).
- **Operational Dependencies & Risks:** Requires CRM read-only integration, accurate first-party search pipeline freshness (<48h lag), enterprise SSO/RBAC before production rollout, and legal/compliance sign-off on data governance.

---

## 16. Operational Handover

- **Runbooks & Reproducibility:**
  - Data generation & DuckDB build: `python data/generate_synthetic_data.py`
  - Offline evidence & hash verification: `python -m evals.reproduce_evidence`
  - Independent commercial math audit: `python -m evals.verify_commercial_math`
  - BigQuery Sandbox verification (independent project): `scripts/load_bigquery.py` & `scripts/run_bigquery_queries.py`
  - Stage 6 checks: `python -m evals.verify_frozen_artifacts`, `python -m evals.posthoc_stage6_assessment`, revalidation plan in [`BIGQUERY_REVALIDATION_PLAN.md`](BIGQUERY_REVALIDATION_PLAN.md)
  - Public container deployment: `Dockerfile` + `render.yaml` locked to `PUBLIC_DEMO_LOCK=true`, `DEMO_MODE=replay`, `ALLOW_LIVE_AI=false`, `ANALYTICS_BACKEND=duckdb`, `COOKIE_SECURE=true`.
- **Legacy Continuity:** Original Brightline Process Design ([`process/launch-and-feedback-loop.md`](../process/launch-and-feedback-loop.md)), CLI scripts (`workflows/*.py`), and offline tests (`tests/test_render.py`) remain documented and passing.

---

## 17. Risks, Limitations, and Future Opportunities

### Explicit Limitations
1. **Synthetic Data Only:** All 45 advertisers, 80 opportunities, 55 campaigns, and 8 experiments are fictional; no real-world commercial lift has been measured.
2. **Author-Labeled, Small Benchmarks:** Held-out v2 labels reflect author judgment rather than an independent multi-rater panel. n = 10 per workflow, with 1–2 positive cases for escalation and clarification.
2a. **Corrected SQL re-verified:** queries `01` and `09` changed in Stage 6 and were re-verified in BigQuery Sandbox (0 row differences). Billing was directly confirmed disabled by the Product Owner via `gcloud billing projects describe` (`billingEnabled: false`).
3. **Public Demo Constraints:** Recorded traces replay historical Claude responses only when `input_sha256` matches; non-recorded accounts use deterministic grounded synthesis (never disguised as live Claude); Render Free hosting spins down after 15 minutes idle (~60s cold start) and resets ephemeral in-memory sessions on restart.
4. **Enterprise Gaps Deferred Beyond MVP:** No SSO/RBAC authentication, no live CRM/ad-server webhooks, no external multi-tenant advertiser portal, and BigQuery Sandbox verification tables expire after 60 days (`2027-01-28`).

### Future Post-MVP Opportunities (v1.1 / v2.0)
- **v1.1:** Exportable PDF Advertiser Media Plan Briefs; deterministic post-check flagging outreach drafts that omit verbatim `account_name`; multi-rater human eval rubric on real anonymized calls.
- **v2.0:** Enterprise SSO/RBAC, read-only CRM/Ad-Server connectors (Salesforce/HubSpot, GAM), and live billing-enabled BigQuery backend proxy with query caching and materialized daily marts.
