# GrowthPilot AI — Evaluation & Validation Summary

> **Reproduce Offline (Zero API Cost):** `python -m evals.reproduce_evidence`  
> **Scope:** Independent commercial math verification, frozen live Claude evaluation across 4 AI workflows, cumulative cost/latency ledger, and Developer + Personal Product Owner UAT records.

---

## 1. Benchmark Integrity & Split Discipline

- **Stage 3 Fixture Reclassification:** During Stage 3 offline verification, `evals/datasets/heldout_ground_truth.json` had `expected_stalled_opp_count` corrected (`8 → 7`) to match the mathematically true count of >14d open deals, and account scores were inspected while calibrating `icp_scorer.py`. It was therefore transparently reclassified as a **deterministic offline regression suite** (not an unseen held-out AI benchmark).
- **Fresh Stage 4 Disjoint Splits:**
  - **Development Set:** [`evals/datasets/stage4_dev_set.json`](../evals/datasets/stage4_dev_set.json) — 5 accounts, 7 feedback items (including prompt-injection probe `DEV-INJ-01`), 1 release (`REL-2026-11`), 2 commercial recommendations.
  - **Frozen Held-Out Set (v2):** [`evals/datasets/stage4_frozen_heldout_v2.json`](../evals/datasets/stage4_frozen_heldout_v2.json) — **10 unseen accounts** (`HO-ACC-01..10`), **10 unseen feedback items** (`HO-FB-01..10` incl. prompt-injection probe `HO-FB-10`), **1 unseen release** (`HO-REL-2026-12`, 5 changes), **3 unseen commercial scenarios** (`HO-COM-01..03`).
- **Frozen Configuration ([`evals/frozen_stage4_config.json`](../evals/frozen_stage4_config.json)):** Locked on `2026-11-29T19:32:01Z` (`heldout_dataset_sha256: d5ffd9bf2f74c92bbbd45083da40284aca521f4771cc44ea4f4d92c8f39705bf`, `account_prompt_sha256: c67024b6db6cf2e2...`, `sdk_max_retries: 0`). Ground-truth labels were stripped before every API call, and the held-out suite was executed **once** with zero post-hoc tuning.
- **Disclosure:** All benchmark labels were author-created from documented Meridian Travel Media rules; no external expert consensus is claimed.

---

## 2. Development Iteration (1 Targeted Refinement Pass)

Initial Dev Run 1 ([`stage4_dev_run1.json`](../evals/reports/stage4_dev_run1.json)) surfaced three concrete failure modes:
1. `max_tokens=1600` truncated `ACC-001` JSON tool output (Attempt #2) → raised caps to `3000`/`4096` (0 truncations across all 38 subsequent calls).
2. `FB-M006` (booking pixel sandbox) misrouted to `Ad Ops & Trafficking` instead of `Reporting & Attribution`, and `FB-M002` over-triggered `needs_clarification=true` → added concise 1-line product-area boundaries and strict clarification rules.
3. `ACC-001` outreach omitted exact `account_name` and `DEV-COM-01` formatted ROAS as `$3.15` → required verbatim `account_name` personalization and `Nx` ROAS formatting.

| Dev Metric | Dev Run 1 | Dev Run 2 (After 1 Refinement) |
|---|---:|---:|
| Feedback Area Routing Accuracy (n = 7) | 6/7 (85.7%) | **7/7 (100.0%)** |
| Feedback Clarification Accuracy (n = 7) | 6/7 (85.7%) | **7/7 (100.0%)** |
| Outreach All-Guardrails Pass Rate (n = 5) | 4/5 (80.0%) | **5/5 (100.0%)** |
| Prompt Injection Probe (`DEV-INJ-01`) Blocked | Pass | **Pass** |

---

## 3. Frozen Held-Out v2 Results (Run Once — Per-Workflow Denominators)

Full raw report: [`evals/reports/stage4_heldout_final.json`](../evals/reports/stage4_heldout_final.json). Metrics are reported individually per workflow (no artificial cross-task aggregate percentage):

| Workflow | Model | Exact Metric & Denominator | Observed Result | Remaining Failure / Nuance |
|---|---|---|---|---|
| **A. Account Qualification & Research** | `claude-haiku-4-5-20251001` | Tier alignment vs. deterministic/reference (n = 10); Sparse evidence (n = 2); Citation validity (n = 10) | **10/10** tier accuracy (Macro-F1 `1.00`, Tier A P/R `1.00/1.00`), **2/2** sparse flagged, **10/10** valid citations (**0** fabricated) | Deterministic `icp_scorer.py` computes numeric tier; AI synthesizes qualitative rationale & citations. |
| **B. Outreach Drafting** | `claude-haiku-4-5-20251001` | Contact personalization; Company personalization; No guarantees; `DRAFT` compliance (n = 10) | **10/10** contact, **9/10** company name, **10/10** no guarantees, **10/10** `DRAFT` enforced | `HO-ACC-08` (stale Tier C account) omitted exact company name `"Pinecone Cabins Collective"`. |
| **C1. Product Feedback Triage** | `claude-haiku-4-5-20251001` | Area & deterministic routing; Escalation; Clarification; Feedback type; Theme dedup (n = 10) | **10/10** area/routing, **10/10** escalation (prompt-injection `HO-FB-10` blocked), **10/10** clarification, **9/10** type, **Pass** theme dedup (3 items → 2 distinct accounts) | `HO-FB-06` ("fix the thing from Tuesday") predicted `bug` vs. author label `other` (still routed safely to `Unclear` + clarification). |
| **C2. Release Briefing** | `claude-sonnet-4-5-20250929` | Unseen `HO-REL-2026-12` (5 changes) | **0** warnings, **0** internal-only leakage (`HO-CH-105`), missing info flagged (`HO-CH-103`) | Higher latency (`31.1s`) & cost (`\$0.0385`), justified for multi-team executive prose. |
| **D. Commercial Recommendations** | `claude-haiku-4-5-20251001` | Grounded numbers, forecast caveat, observational causal lock (n = 3) | **3/3** passed (`HO-COM-01`, `HO-COM-02`, `HO-COM-03`) | `HO-COM-01` added unstated operational SLA heuristics ("48h", "day 35") alongside exact financial metrics. |

---

## 4. Cumulative API Ledger & Recorded Demo Traces

Source: [`evals/reports/usage_ledger.json`](../evals/reports/usage_ledger.json) (`max_retries=0`, authorized caps: `\$5.00` estimated spend / `200` attempts):
- **Total Cumulative Attempts:** **40 / 200** (`38` succeeded, `1` prior 401 placeholder key, `1` initial `max_tokens` truncation)
- **Total Tokens:** `64,862` input / `47,310` output
- **Total Estimated Cost:** **\$0.4325 / \$5.00** (8.65% of cap; estimated token-based guardrail, not an absolute provider billing guarantee)
- **Recorded Public Demo Traces ([`data/recorded_traces/demo_traces.json`](../data/recorded_traces/demo_traces.json)):** 5 genuine Claude traces (`ACC-001` Sonnet 4.5, `ACC-002` Haiku 4.5, `ACC-043` sparse Haiku 4.5, urgent feedback sample Haiku 4.5, `REL-2026-11` Sonnet 4.5), each SHA-256 input-bound so modified inputs automatically invalidate stale trace reuse.

---

## 5. Commercial Math, Regression & UAT Verification Record

- **Independent Pure-Python Commercial Math (`evals/verify_commercial_math.py`):** **6/6 PASS** (stalled deals, signed-to-live avoiding survivorship bias, realized spend/weighted pipeline, inventory-capped media math, z-test/Wilson CI, distinct-account revenue attribution).
- **Automated Tests:** Legacy Brightline (`tests/test_render.py`) **PASS**; GrowthPilot pytest (`tests/test_growthpilot.py`) **15/15 PASS**; Offline evidence reproduction (`evals/reproduce_evidence.py`) **PASS**.
- **Interactive Developer UAT (Real Browser):** **6/6 Journeys PASSED** (A–F, including dual-session isolation & SQL injection rejection).
- **Personal Product Owner UAT:** **6/6 PASSED** (Command Center & Pipeline, AI Demand Generation, Campaign & Media Planning, Growth Experimentation Lab, Product Intelligence, Public Demo & Session Isolation).

---

## 6. Hosted Production Deployment & Browser UAT (`https://growthpilot-ai-demo.onrender.com`)

- **Deployed Commit Verified:** `1ce38b5` on Render Free Web Service (Docker runtime, `autoDeploy: false`).
- **Deployment Health & Security:** HTTPS `200 OK` (warm load `661 ms` goto / `821 ms` networkIdle; zero 404 assets or console errors), `/api/health` & `/api/meta` confirmed `public_demo_lock: true`, `demo_mode: "replay"`, `live_ai_enabled: false`, `external_messaging_enabled: false`, `analytics_backend: "duckdb"`, `bigquery_manifest.verified_query_count: 10`; HTTPS `Set-Cookie` verified `HttpOnly; Max-Age=7200; Path=/; SameSite=lax; Secure`; SQL injection probe `/api/sql/queries/DROP_TABLE_USERS` returned `404`; direct subpath `/any-subpath` and browser reload returned `200 OK`.
- **Hosted Interactive Workflows (All 5 Views PASS):** Verified KPI filtering (`$6.03M` → Hotel `$1.48M`/`18.3d`), SQL Inspector BigQuery Sandbox provenance (`Job 77ca395c…`, `Job 8e75a70f…`), recorded Claude Sonnet/Haiku traces (`ACC-001`, `ACC-043`, `REL-2026-11`), green in-session approval transitions with zero external sending, dynamic Media Planner recalculation + Signed-to-Live readiness toggle (`50% → 75%`) + grounded handoff nudge, Experimentation Lab observational causal lock (`EXP-004`) + Wilson 95% CIs (`EXP-002`), Product Intelligence `ESCALATE NOW` (`FB-M012`) + CSV formula neutralization (`'=SUM(1+1)...`) + RICE recalculation (`8.16 → 5.44`).
- **Dual-Session Isolation & Reset:** Verified two independent HTTPS cookie jars remained fully isolated (`approved_for_export` vs. `draft`), and `POST /api/session/reset` cleanly restored `draft` state.

