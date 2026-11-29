# GrowthPilot AI — Evaluation & Validation Plan

> **Purpose:** Provide reproducible, measurable offline and bounded-live validation across all 10 commercial, analytical, and AI safety dimensions before public deployment.

---

## 1. Benchmark Structure & Splits

- **Frozen Benchmark Configuration:** `evals/benchmark_config.json` pins `dataset_seed=42`, `schema_version="1.0"`, `temperature=0`, and prompt template hashes.
- **Dev vs. Held-Out Split:**
  - `evals/datasets/dev_ground_truth.json`: Used during development/prompt iteration.
  - `evals/datasets/heldout_ground_truth.json`: Frozen held-out benchmark (accounts, signals, feedback items, launch readiness cases, media-plan scenarios, SQL expected totals, and adversarial probes) used for final Stage 4 reporting.

## 2. Evaluation Criteria & Scoring Rules

| # | Evaluation Area | Method | Pass Threshold |
|---|---|---|---|
| 1 | Account Qualification Correctness | Tier A/B/C macro-F1 & Tier A recall vs. author-labeled ground truth | Macro-F1 ≥ 0.85, Tier A Recall ≥ 0.90 |
| 2 | Evidence-Grounded Account Research | Deterministic citation check (every `[SIG-xxx]` exists on account) + missing-field probe check | 100% valid citations; 0% fabricated facts |
| 3 | Buying-Signal Interpretation | Signal relevance & urgency classification vs. labeled tags | Accuracy ≥ 0.85 |
| 4 | Outreach Factual Accuracy & Personalization | Deterministic validator (contact/account/signal match, zero invented numbers, draft-only status) + rubric score | 100% guardrail pass; ≥ 3.4/4.0 rubric |
| 5 | Pipeline Analysis Accuracy | Deterministic exact-match tests on conversion rates, stalled exposure, velocity | 100% exact match |
| 6 | Campaign Readiness Detection | Precision & recall on missing creative specs, tracking pixels, overdue milestones | 100% precision & recall |
| 7 | Media Forecast Calculation Correctness | Unit assertions (`abs(err) < 1e-6`) + mandatory non-guarantee disclaimer | 100% pass |
| 8 | Commercial SQL Query Accuracy | DuckDB vs. expected ground-truth totals + Stage 4 BigQuery cross-engine parity | 100% row/aggregate parity (`±0.01%`) |
| 9 | Product Feedback Triage & Routing | Legacy Brightline regression + Meridian held-out routing, distinct-account theme count, `ESCALATE NOW` | 100% routing & count accuracy; ≥ 0.85 classification F1 |
| 10 | Operational Workflow Reliability | Schema conformance, latency (p50/p95), token/USD cost cap telemetry | ≥ 99% schema valid; hard cap ≤ $15.00 live |

## 3. Execution Modes

- **Offline Mode (Zero Cost, CI Default):** `python3 -m evals.run_eval --mode replay --split heldout`
- **Live Mode (Stage 4 Only, Budget-Capped):** `python3 -m evals.run_eval --mode live --split heldout --max-budget-usd 15.0`
