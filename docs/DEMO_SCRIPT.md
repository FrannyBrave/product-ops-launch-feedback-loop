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
  1. Highlight top KPIs: **\$6.03M realized** (`77.5%` of `\$7.77M` target), **\$1.86M qualified open pipeline**, **\$1.02M stalled (>14d)** across 7 deals, and **Avg Signed-to-Live 12d** with the amber note: *Hotel vertical averages 18.3d*.
  2. Filter **Vertical → `Hotel & Resort`** to show dynamic SQL filtering (`\$1.48M` realized, `18.3d` S2L, `\$313K` stalled). Reset to `All`.
  3. Click **Inspect SQL** → show Query `01` or `02` (`Parity Verified vs. BigQuery Sandbox — Job ...`). Close drawer.
- **Narration:** *"Here is our revenue problem in two numbers: we have \$1.02M stalled mid-funnel and Hotel & Resort campaigns taking 18.3 days from IO signature to live launch versus 8.1 days for Airlines. All 10 underlying queries are written in BigQuery Standard SQL, loaded and verified live in BigQuery Sandbox across 17 tables with 100% numeric parity against local DuckDB—which is what powers this zero-credential public demo."*

---

## 2. Qualify an Untapped Advertiser & Enforce Human Approval (60 seconds)
- **Navigation:** Click **AI Demand Gen**.
  1. Select **Visit Cascadia Tourism (`ACC-001`)** (Tier A, ICP `87.2`, `+43%` YoY search spike, 5 signals). Point out the **`Recorded Historical Claude Trace (claude-sonnet-4-5...)`** badge and inline `[SIG-xxx]` citations.
  2. Briefly click **Veridian Heritage Stays (`ACC-043`)** to show the **"Flag, Don't Guess"** guardrail: `Tier C`, `Missing Evidence` box, `[HOLD DRAFT]`.
  3. Return to `ACC-001`, show the editable outreach draft, and click **Approve for Export** (banner turns green; external sending remains disabled).
- **Narration:** *"To close the pipeline gap efficiently, reps configure deterministic ICP weights—so numeric scoring never hallucinates—and Claude synthesizes grounded briefs citing exact first-party search signals. When an account lacks evidence like Veridian Heritage Stays, both the deterministic scorer and Claude hold it in Tier C rather than inventing a pitch. And nothing ever auto-sends—every draft requires human approval."*

---

## 3. Connect Pre-Sale Media Scenarios to Post-Sale Launch Velocity (50 seconds)
- **Navigation:** Click **Campaigns & Media**.
  1. On **Media Planning Simulator**, adjust the budget slider (`\$75K` → `\$35K`) to show Low/Base/High ranges, transparent formulas, inventory-cap protection, and the mandatory non-guarantee disclaimer.
  2. Switch to **Signed-to-Live Workspace**, highlight the `18.3d` Hotel & Resort bottleneck (`18` creative spec + `18` pixel issues, `\$559K` budget at risk), click a missing `creative_spec` checkbox on `Driftwood Boutique Inns` (`50% → 75%`), and click **Generate Handoff Nudge**.
- **Narration:** *"Stalled deals often stall because buyers don't trust black-box impressions, so AEs share transparent benchmark scenarios with explicit non-guarantee disclaimers. Once signed, Ad Ops tracks every creative and pixel dependency—turning a 18.3-day Hotel activation drag into actionable Sales-to-Ad-Ops handoffs."*

---

## 4. Enforce Statistical & Causal Discipline on Growth Channels (35 seconds)
- **Navigation:** Click **Experimentation Lab**.
  1. Point to `EXP-001` (Randomized Email Signal Hook → **Scale**, `p=0.0093`).
  2. Filter to `Event` and show `EXP-004` (**Observational Causal Lock** blocking `Scale` despite `+12.7 pp` raw difference) and `EXP-002` (underpowered LinkedIn test with Wilson 95% CIs).
- **Narration:** *"For outbound channel testing, the statistical engine runs deterministic z-tests, Wilson confidence intervals, and power checks—and programmatically locks observational event comparisons so nobody mistakes self-selection bias for causal lift."*

---

## 5. Close the Loop into a Revenue-Linked Roadmap (45 seconds)
- **Navigation:** Click **Product Intelligence**.
  1. Point to the red **`ESCALATE NOW`** outage banner (`FB-M012`) and the deduplicated themes table (`7 mentions / 6 distinct accounts` counted in code).
  2. Switch to **Revenue-Linked RICE** (`POPP-01` Creative Spec Validator: RICE `12.15`, `\$1.61M` exposure; `POPP-02` Pixel Sandbox: `\$2.41M` exposure).
  3. Switch to **Release Briefings** to show `MTM-309` flagged in `Needs Info`, internal-only `MTM-315` excluded from customer notes, and the recorded Sonnet 4.5 trace.
- **Narration:** *"Finally, I preserved and evolved the repository's original Product Ops workflows—connecting advertiser feedback directly to distinct-account pipeline and spend. That makes the roadmap decision obvious: prioritize pre-flight creative validation and a self-serve pixel sandbox because they directly solve our 18.3-day Hotel launch bottleneck."*

---

## Key Architecture & Tradeoff Talking Points (If Asked in Q&A)
- **Cost-Quality Model Routing:** Used Claude Haiku 4.5 (`\$0.007–\$0.010`/call) for account research, outreach, feedback triage, and commercial recs (10/10 held-out tier & routing accuracy, 9/10 company name & type accuracy) and reserved Sonnet 4.5 (`\$0.04`/call) for multi-audience release briefings—completing all 40 Stage 4 calls for **\$0.4325**.
- **BigQuery 10 MiB/Table Billing Discovery:** Enforced a `50 MB` per-query guardrail; 3 multi-table joins hit BigQuery's `10 MiB/table` minimum billing floor (`52–63 MB` billed on `<20 KB` scanned). Rather than silently raising limits, I documented the rejections and obtained a narrowly scoped `70 MB` override within the `500 MB` aggregate Sandbox cap.
- **Honest Limitations:** 100% synthetic Meridian Travel Media data, author-labeled eval benchmarks, no live customer pilot or real-world revenue attribution, and ephemeral in-memory demo sessions locked against paid API/cloud calls.
