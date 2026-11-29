# GrowthPilot AI — Interview Demonstration Script (3–5 Minutes)

> **Live Hosted Demo URL:** [https://growthpilot-ai-demo.onrender.com](https://growthpilot-ai-demo.onrender.com)  
> **Pre-Interview Tip (Render Free Tier):** Open the URL ~60 seconds before screen-sharing to wake the container if it has spun down after 15 minutes of inactivity; click **Reset Demo Session** in the sidebar to start cleanly in `draft` state.  
> **Narrative Arc:** Don't give a feature tour. Walk the interviewer through a single commercial revenue problem at fictional **Meridian Travel Media**—from spotting a revenue gap in SQL, to qualifying an untapped high-intent advertiser with grounded AI, to diagnosing campaign activation drag, evaluating an outbound experiment with statistical discipline, and turning revenue-linked feedback into a prioritized roadmap decision.

---

## 0. Opening Framing (20 seconds)
- **Screen:** `Command & Pipeline` (`/`). Point to the top indigo Public Demo Mode banner.
- **Narration:** *"GrowthPilot AI is a commercial intelligence platform I built for a fictional B2B travel media network—Meridian Travel Media—using 100% synthetic data, zero visitor API keys, and zero external sending. Every number you see is computed deterministically in SQL or Python; AI is strictly bounded to synthesis, outreach drafting with human approval, and feedback triage."*

---

## 1. Spot the Revenue Gap & Inspect Real BigQuery SQL (60 seconds)
- **Navigation:** Stay on **Command & Pipeline**.
  1. Highlight top KPIs: **\$6.03M delivered** (`77.5%` of `\$7.77M` target), **\$1.86M qualified open pipeline — but only \$340K closes in Q4** (Q4 coverage `0.15x` of target, `0.21x` of the remaining gap), **\$1.02M stalled (>14d)** across 7 deals, and **Avg Signed-to-Live 12d (launched only)** with 9 outstanding campaigns (oldest 19d).
  2. Filter **Vertical → `Hotel & Resort`** to show that every KPI follows the filter (`\$1.48M` delivered, `90%` win rate, `\$0` Q4-closing pipeline, `18.3d` S2L, `\$313K` stalled). Reset to `All`.
  3. Click **Inspect SQL** → show Query `02` (*Matches Historical BigQuery Sandbox Result — Job 8e75a70f…*), then Query `01` (*Corrected Query — Matches Stage 6 BigQuery Sandbox Re-verification, Job 710712a8…*). Close drawer.
- **Narration:** *"In this synthetic scenario the problem shows up in three numbers: Q4 is badly under-covered because most qualified pipeline closes in January, \$1.02M is stalled mid-funnel, and launched Hotel & Resort campaigns took 18.3 days from IO signature to live versus 8.1 for Airlines. All 10 queries are BigQuery Standard SQL. They were executed in a BigQuery Sandbox with zero row differences against local DuckDB. When an independent review found the Q4 coverage definition counted 2027 deals, I corrected it and re-verified the corrected query in BigQuery. The app only shows a verified badge when the evidence matches the current SQL."*

---

## 2. Qualify an Untapped Advertiser & Enforce Human Approval (60 seconds)
- **Navigation:** Click **AI Demand Gen**.
  1. Select **Visit Cascadia Tourism (`ACC-001`)** (Tier A, ICP `87.2`, `+43%` YoY search spike, 5 signals). Point out the **`Recorded Historical Claude Trace (claude-sonnet-4-5...)`** badge (a historical recording; this request makes no API call) and inline `[SIG-xxx]` citations (IDs are checked; the claims are not fact-checked).
  2. Briefly click **Veridian Heritage Stays (`ACC-043`)** to show the **"Flag, Don't Guess"** guardrail: `Tier C`, `Missing Evidence` box, `[HOLD DRAFT]`.
  3. Return to `ACC-001`, show the editable outreach draft, and click **Approve for Export** (banner turns green; external sending remains disabled).
- **Narration:** *"Tiering is deterministic and configurable. Claude writes the research brief and drafts, with signal citations that are ID-checked. In evaluation Claude agreed with the deterministic tier 10 out of 10 times, but it was given that tier and told to align, so I don't claim that as AI accuracy. Zero-signal accounts like Veridian Heritage Stays are held in Tier C by rule. And nothing auto-sends: every draft needs human approval."*

---

## 3. Connect Pre-Sale Media Scenarios to Post-Sale Launch Velocity (50 seconds)
- **Navigation:** Click **Campaigns & Media**.
  1. On **Media Planning Simulator**, adjust the budget (`\$75K` → `\$35K`) to show Conservative/Base/Upside ranges (labels state the real assumptions, e.g. ≈ −30% conversions per \$), transparent formulas, and the non-guarantee disclaimer. Then enter a very large budget over 1 week to show **requested vs. deliverable vs. unspendable** budget when inventory caps delivery.
  2. Switch to **Signed-to-Live Workspace**, highlight the `18.3d` Hotel & Resort bottleneck (`18` creative spec + `18` pixel issues, `\$559K` budget at risk), click a missing `creative_spec` checkbox on `Driftwood Boutique Inns` (`50% → 75%`), and click **Generate Handoff Nudge**.
- **Narration:** *"Stalled deals often stall because buyers don't trust black-box impressions, so AEs share transparent benchmark scenarios with explicit non-guarantee disclaimers. Once signed, Ad Ops tracks every creative and pixel dependency—turning a 18.3-day Hotel activation drag into actionable Sales-to-Ad-Ops handoffs."*

---

## 4. Enforce Statistical & Causal Discipline on Growth Channels (35 seconds)
- **Navigation:** Click **Experimentation Lab**.
  1. Point to `EXP-001` (Randomized Email Signal Hook): **significant** (`p=0.0093`) **but underpowered** (340/arm vs. 394 planned) → **Iterate — replicate**, not Scale.
  2. Filter to `Event` and show `EXP-004` (**Observational Causal Lock** despite a `+12.7 pp` raw difference). Then show `EXP-002` (**Running** — no interim verdict), noting the difference between per-arm rate intervals and the lift interval.
- **Narration:** *"The engine won't call a winner unless a completed randomized test is both significant and adequately powered, so this registry currently has zero 'Scale' calls. It locks observational comparisons and running tests, and it documents what it doesn't correct for: multiple comparisons and sequential peeking."*

---

## 5. Close the Loop into a Revenue-Linked Roadmap (45 seconds)
- **Navigation:** Click **Product Intelligence**.
  1. Point to the red **`ESCALATE NOW`** outage banner (`FB-M012`) and the deduplicated themes table (`7 mentions / 6 distinct accounts` counted in code).
  2. Switch to **Revenue-Linked RICE** (`POPP-01` Creative Spec Validator: RICE `12.15`, `\$1.61M` exposure; `POPP-02` Pixel Sandbox: `\$2.41M` exposure).
  3. Switch to **Release Briefings** to show the provenance badge (recorded Sonnet 4.5 trace), `MTM-309` flagged in `Needs Info`, and the validation line confirming internal-only `MTM-315`'s ID is absent from customer notes (an ID check).
- **Narration:** *"Finally, I evolved the repository's original Product Ops workflows to connect feedback with distinct-account pipeline and spend. Exposure isn't incremental revenue and isn't additive across items, but it supports a prioritization hypothesis: pre-flight creative validation and a pixel sandbox target the Hotel launch bottleneck. I'd validate that in a pilot."*

---

## Key Architecture & Tradeoff Talking Points (If Asked in Q&A)
- **Cost-Quality Model Routing:** Used Claude Haiku 4.5 (`\$0.007–\$0.010`/call) for account research, outreach, feedback triage, and commercial recs (held-out: product area 10/10, feedback type 9/10, company name 9/10; tier agreement 10/10 with the supplied deterministic tier; commercial recs 3/3 keyword checks but 1/3 substantively grounded on review) and reserved Sonnet 4.5 (`\$0.04`/call) for multi-audience release briefings—completing all 40 Stage 4 calls for **\$0.4325**.
- **BigQuery 10 MiB/Table Billing Discovery:** Enforced a `50 MB` per-query guardrail; 3 multi-table joins hit BigQuery's `10 MiB/table` minimum billing floor (`52–63 MB` billed on `<20 KB` scanned). Rather than silently raising limits, I documented the rejections and obtained a narrowly scoped `70 MB` override within the `500 MB` aggregate Sandbox cap.
- **Honest Limitations:** 100% synthetic Meridian Travel Media data, author-labeled eval benchmarks, no live customer pilot or real-world revenue attribution, and ephemeral in-memory demo sessions locked against paid API/cloud calls.
