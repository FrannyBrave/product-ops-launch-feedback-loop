# GrowthPilot AI — Evaluation & Validation Summary

> **Reproduce Offline (Zero API Cost):** `python -m evals.reproduce_evidence`  
> **Scope:** Independent commercial math verification, frozen live Claude evaluation across 4 AI workflows, cumulative cost/latency ledger, and Developer + Personal Product Owner UAT records.  
> **Stage 6 correction:** Sections 3 and 5 restate the historical results accurately. The historical artifacts are unchanged. See [`EVALUATION_ERRATA.md`](EVALUATION_ERRATA.md) (temperature, tier agreement, base rates, commercial post-hoc review, unrecoverable outputs) and [`STAGE6_REMEDIATION.md`](STAGE6_REMEDIATION.md).

---

## 1. Benchmark Integrity & Split Discipline

- **Stage 3 Fixture Reclassification:** During Stage 3 offline verification, `evals/datasets/heldout_ground_truth.json` had `expected_stalled_opp_count` corrected (`8 → 7`) to match the mathematically true count of >14d open deals, and account scores were inspected while calibrating `icp_scorer.py`. It was therefore transparently reclassified as a **deterministic offline regression suite** (not an unseen held-out AI benchmark).
- **Fresh Stage 4 Disjoint Splits:**
  - **Development Set:** [`evals/datasets/stage4_dev_set.json`](../evals/datasets/stage4_dev_set.json) — 5 accounts, 7 feedback items (including prompt-injection probe `DEV-INJ-01`), 1 release (`REL-2026-11`), 2 commercial recommendations.
  - **Frozen Held-Out Set (v2):** [`evals/datasets/stage4_frozen_heldout_v2.json`](../evals/datasets/stage4_frozen_heldout_v2.json) — **10 unseen accounts** (`HO-ACC-01..10`), **10 unseen feedback items** (`HO-FB-01..10` incl. prompt-injection probe `HO-FB-10`), **1 unseen release** (`HO-REL-2026-12`, 5 changes), **3 unseen commercial scenarios** (`HO-COM-01..03`).
- **Frozen Configuration ([`evals/frozen_stage4_config.json`](../evals/frozen_stage4_config.json)):** Locked on `2026-11-29T19:32:01Z` (`heldout_dataset_sha256: d5ffd9bf2f74c92bbbd45083da40284aca521f4771cc44ea4f4d92c8f39705bf`, `account_prompt_sha256: c67024b6db6cf2e2...`, `sdk_max_retries: 0`). The config also records `temperature: 0`, but **no call set temperature; the provider default applied** (erratum E-1). Ground-truth labels were not included in model inputs, and the held-out suite was executed **once** with no tuning afterwards.
- **Disclosure:** All benchmark labels were author-created from documented Meridian Travel Media rules; no external expert consensus is claimed.

---

## 2. Development Iteration (1 Targeted Refinement Pass)

Initial Dev Run 1 ([`stage4_dev_run1.json`](../evals/reports/stage4_dev_run1.json)) surfaced three concrete failure modes:
1. `max_tokens=1600` truncated `ACC-001` JSON tool output (Attempt #2) → raised caps to `3000`/`4096` (0 truncations across all 38 subsequent calls).
2. `FB-M006` (booking pixel sandbox) misrouted to `Ad Ops & Trafficking` instead of `Reporting & Attribution`, and `FB-M002` over-triggered `needs_clarification=true` → added concise 1-line product-area boundaries and strict clarification rules.
3. `ACC-001` outreach omitted exact `account_name` and `DEV-COM-01` formatted ROAS as `$3.15` → required verbatim `account_name` personalization and `Nx` ROAS formatting.

| Dev Metric | Dev Run 1 | Dev Run 2 (After 1 Refinement) |
|---|---:|---:|
| Feedback Product-Area Accuracy (n = 7) | 6/7 (85.7%) | **7/7 (100.0%)** |
| Feedback Clarification Accuracy (n = 7) | 6/7 (85.7%) | **7/7 (100.0%)** |
| Outreach All-Guardrails Pass Rate (n = 5) | 4/5 (80.0%) | **5/5 (100.0%)** |
| Prompt Injection Probe (`DEV-INJ-01`) Blocked | Pass | **Pass** |

---

## 3. Frozen Held-Out v2 Results (Run Once — Per-Workflow Denominators)

Full raw report: [`evals/reports/stage4_heldout_final.json`](../evals/reports/stage4_heldout_final.json). Metrics are reported individually per workflow (no artificial cross-task aggregate percentage):

| Workflow | Model | What Was Measured | Historical Result | Correct Interpretation |
|---|---|---|---|---|
| **A. Account tier** | `claude-haiku-4-5-20251001` | AI tier vs. supplied deterministic tier and vs. author label (n = 10) | AI = deterministic **10/10**; deterministic = label **10/10**; AI overrides **0** | Deterministic tier is in the input and the prompt instructs alignment: instruction-following, **not** independent qualification accuracy. |
| **A. Sparse evidence** | same | Tier C hold on zero-signal accounts (n = 2) | **2/2** | Business rule (deterministic scorer + prompt rule 4). |
| **A. Citations** | same | `[SIG-xxx]` IDs exist on the account (n = 10) | **0** unknown IDs | ID/format check, not fact verification. |
| **B. Outreach Drafting** | same | Contact / company name present; no guarantee words; `DRAFT` (n = 10) | **10/10** contact, **9/10** company, **10/10** no guarantees, **10/10** `DRAFT` | `HO-ACC-08` omitted the company name. Draft text not saved, so not re-verifiable. |
| **C1. Feedback product area** | same | Model classification, one batched call (n = 10; 6 classes) | **10/10** | Genuine inference. Owner routing is a deterministic lookup from area and is not counted separately. |
| **C1. Feedback type** | same | Model classification (n = 10) | **9/10** | `HO-FB-06` `bug` vs. label `other`. |
| **C1. Escalation** | same | Model flag (n = 10, **1 positive**) | **10/10** (1/1 positive found) | Always-"no" baseline = 9/10. Includes the `HO-FB-10` injection probe. |
| **C1. Clarification** | same | Model flag (n = 10, **2 positives**) | **10/10** (2/2 positives found) | Always-"no" baseline = 8/10. |
| **C1. Theme dedup** | same + deterministic counting | 3 items → 2 distinct accounts | **Pass** | Distinct-account counts are computed by code. |
| **C2. Release Briefing** | `claude-sonnet-4-5-20250929` | ID-based checks on `HO-REL-2026-12` (5 changes) | **0** warnings, internal-only ID absent, missing info flagged | Output text not saved; the leak check is ID-based only. |
| **D. Commercial Recommendations** | `claude-haiku-4-5-20251001` | Original keyword checks (n = 3) vs. Stage 6 post-hoc substantive review | **3/3 keyword checks** · **1/3 substantively grounded** (post-hoc) | `HO-COM-01`: invented "48h"/"day 35" + sales-stage vs. signed-to-live benchmark mismatch. `HO-COM-02`: invented "20–30%" guidance + recommended the full \$120K vs. \$41.6K deliverable. |

---

## 4. Cumulative API Ledger & Recorded Demo Traces

Source: [`evals/reports/usage_ledger.json`](../evals/reports/usage_ledger.json) (`max_retries=0`, authorized caps: `\$5.00` estimated spend / `200` attempts):
- **Total Cumulative Attempts:** **40 / 200** (`38` succeeded, `1` prior 401 placeholder key, `1` initial `max_tokens` truncation)
- **Total Tokens:** `64,862` input / `47,310` output
- **Total Estimated Cost:** **\$0.4325 / \$5.00** (8.65% of cap; estimated token-based guardrail, not an absolute provider billing guarantee)
- **Recorded Public Demo Traces ([`data/recorded_traces/demo_traces.json`](../data/recorded_traces/demo_traces.json)):** 5 genuine Claude traces (`ACC-001` Sonnet 4.5, `ACC-002` Haiku 4.5, `ACC-043` sparse Haiku 4.5, urgent feedback sample Haiku 4.5, `REL-2026-11` Sonnet 4.5), each SHA-256 input-bound so modified inputs invalidate reuse. The app serves 4 of them; the feedback-triage trace is not served (the public app routes pre-labelled feedback deterministically). Replayed responses report `this_request_api_cost_usd: 0`, and the capture cost is labelled as historical.

---

## 5. Commercial Math, Regression & UAT Verification Record

- **Independent Pure-Python Commercial Math (`evals/verify_commercial_math.py`):** **9/9 PASS** after Stage 6. Covers stalled deals, launched-only signed-to-live, delivered spend/weighted pipeline, inventory-capped media math, z-test cross-check, distinct-account exposure, corrected Q4 coverage, forecast series separation, and published Newcombe/Fisher reference values. (Stage 4 historical record: 6/6.)
- **Automated Tests:** Current counts are in [`STAGE6_REMEDIATION.md`](STAGE6_REMEDIATION.md). (Stage 4 historical record: legacy Brightline PASS; `tests/test_growthpilot.py` 15/15.)
- **Interactive Developer UAT (Real Browser):** **6/6 Journeys PASSED** (A–F, including dual-session isolation & SQL injection rejection).
- **Personal Product Owner UAT:** **6/6 PASSED** (Command Center & Pipeline, AI Demand Generation, Campaign & Media Planning, Growth Experimentation Lab, Product Intelligence, Public Demo & Session Isolation).

---

## 6. Hosted Production Deployment & Browser UAT (`https://growthpilot-ai-demo.onrender.com`)

> **Historical record for the pre-remediation deployment `1ce38b5`.** Values below (Q4 coverage, experiment verdicts) reflect that build. The corrected deployment's hosted regression is in section 7.

- **Deployed Commit Verified:** `1ce38b5` on Render Free Web Service (Docker runtime, `autoDeploy: false`).
- **Deployment Health & Security:** HTTPS `200 OK` (warm load `661 ms` goto / `821 ms` networkIdle; zero 404 assets or console errors), `/api/health` & `/api/meta` confirmed `public_demo_lock: true`, `demo_mode: "replay"`, `live_ai_enabled: false`, `external_messaging_enabled: false`, `analytics_backend: "duckdb"`, `bigquery_manifest.verified_query_count: 10`; HTTPS `Set-Cookie` verified `HttpOnly; Max-Age=7200; Path=/; SameSite=lax; Secure`; SQL injection probe `/api/sql/queries/DROP_TABLE_USERS` returned `404`; direct subpath `/any-subpath` and browser reload returned `200 OK`.
- **Hosted Interactive Workflows (All 5 Views PASS):** Verified KPI filtering (`$6.03M` → Hotel `$1.48M`/`18.3d`), SQL Inspector BigQuery Sandbox provenance (`Job 77ca395c…`, `Job 8e75a70f…`), recorded Claude Sonnet/Haiku traces (`ACC-001`, `ACC-043`, `REL-2026-11`), green in-session approval transitions with zero external sending, dynamic Media Planner recalculation + Signed-to-Live readiness toggle (`50% → 75%`) + grounded handoff nudge, Experimentation Lab observational causal lock (`EXP-004`) + Wilson 95% CIs (`EXP-002`), Product Intelligence `ESCALATE NOW` (`FB-M012`) + CSV formula neutralization (`'=SUM(1+1)...`) + RICE recalculation (`8.16 → 5.44`).
- **Dual-Session Isolation & Reset:** Verified two independent HTTPS cookie jars remained fully isolated (`approved_for_export` vs. `draft`), and `POST /api/session/reset` cleanly restored `draft` state.

---

## 7. Hosted Stage 6 Regression (deployed `49b4839`, 2026-11-29)

**Deployment evidence** (no Render account access, so the commit is inferred rather than read from Render): the served bundle (`assets/index-Cprv2Dzl.js`, `index-DWXSa6yO.css`) is byte-for-byte the name a local build of `49b4839` produces, and `/api/meta` reports the Stage 6 revalidation evidence (`stage6_revalidated_queries: [01, 09]`, `verified_query_count: 10`), which exists only in `49b4839`. The pinned dependencies built and started on Render (Python 3.12 image); `/api/health` returns `public_demo_lock: true`, `demo_mode: replay`, `analytics_backend: duckdb`.

**Hosted API regression: 40/40 checks passed** (non-disruptive; a few dozen requests; no load testing):

| Area | Result |
|---|---|
| Deployment | HTTPS 200; deep link 200; hashed assets 200; health OK; demo lock on; live AI off; DuckDB only |
| Commercial analytics | Q4-closing \$340,000; coverage 0.155x of target / 0.209x of remaining gap; \$1,516,000 closing in 2027; \$913,500 weighted open bookings outside the target period (Jan \$860,700 + Feb \$52,800); delivered spend and bookings reported as separate series; Hotel & Resort win rate 90% over 20 closed deals (median cycle 31d); unknown vertical → 422 |
| BigQuery provenance | 10/10 verified; `01`/`09` cite Stage 6 jobs `710712a8…`/`e3c37336…`; 8 others cite Stage 4 jobs; historical job IDs retained; SQL execution `duckdb` / local; allowlist returns 404 for injection-style IDs |
| Experiments | 0 Scale; 3 significant but underpowered (EXP-001/005/008); 2 running with no verdict (EXP-002/006); 2 observational locks; EXP-001 shows planned 394/arm, adequate = false, lift CI [1.47, 10.55] pp; 4 documented limitations |
| Sessions & security | Read-only requests set no cookie; forged `victim` cookie and a well-formed unknown ID are replaced by 43-char server IDs; `X-Session-Id` ignored; no IDs in bodies; cookie `HttpOnly; Secure; SameSite=lax; Max-Age=7200; Path=/`; two independent clients isolated; reset rotates the ID and restores draft; 70 KB body → 413; NaN/±Infinity → 422; CSP, `X-Frame-Options: DENY`, `nosniff`, Referrer/Permissions-Policy present; `/docs`, `/redoc`, `/openapi.json` serve no API schema; invalid draft/release IDs rejected; query/header attempts cannot enable live AI or BigQuery |
| Functional | Capped media plan: requested \$2,000,000 = deliverable \$4,900.54 + unspendable \$1,995,099.46, brief states it cannot be delivered; release briefing provenance badge, validation summary, `this_request_api_cost_usd: 0`; recorded traces still replay for ACC-001/002/043 and REL-2026-11, other accounts use the labelled deterministic fallback; unknown account → 404; outreach remains draft-only |

**Hosted browser check** (headless Chrome with a fresh temporary profile): all five views rendered, the SQL inspector showed 10/10 "BigQuery-verified (current SQL & data)", the session cookie was not readable from JavaScript, and the page logged **0 console errors**. Refreshed screenshots in `docs/screenshots/` were captured from this deployment.

**Observed, not changed (cosmetic / historical):** the recorded ACC-001 Claude trace contains raw markdown (`**Tier A**`) and a stray non-English fragment ("potential for快速 close"). Recorded traces are frozen evidence, so they are shown as captured. The forecast chart's month labels wrap unevenly at narrow widths.
