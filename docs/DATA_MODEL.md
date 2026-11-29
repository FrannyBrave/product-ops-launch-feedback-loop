# GrowthPilot AI — Commercial Data Model & Synthetic Scenarios

> **Seed:** `42` (100% deterministic reproducible generation via `data/generate_synthetic_data.py`)  
> **Time Horizon:** 12 months (`2025-12-01` through `2026-11-30`)  
> **Fictional Universe:** Meridian Travel Media (MTM) — synthetic accounts, contacts, campaigns, delivery, experiments, and product feedback.

---

## 1. Entity Schema Summary (17 Relational Tables)

| # | Table Name | Primary Key | Foreign Keys | Approx. Rows | Grain |
|---|---|---|---|---:|---|
| 1 | `advertiser_accounts` | `account_id` | — | 45 | 1 row per fictional B2B travel advertiser |
| 2 | `account_contacts` | `contact_id` | `account_id` | 110 | 1 row per fictional buyer/planner contact |
| 3 | `buying_signals` | `signal_id` | `account_id` | 160 | 1 row per observed commercial/demand signal |
| 4 | `growth_experiments` | `experiment_id` | — | 8 | 1 row per outbound/channel growth experiment |
| 5 | `outreach_activities` | `outreach_id` | `account_id`, `contact_id`, `experiment_id` (nullable) | 280 | 1 row per outbound touch (email/linkedin/event) |
| 6 | `meetings` | `meeting_id` | `account_id`, `outreach_id` (nullable) | 95 | 1 row per sales discovery/pitch meeting |
| 7 | `sales_opportunities` | `opp_id` | `account_id` | 75 | 1 row per sales opportunity (`new_logo`/`expansion`/`renewal`) |
| 8 | `opportunity_stage_history` | `history_id` | `opp_id` | 260 | 1 row per stage entry/exit transition |
| 9 | `revenue_targets` | `target_id` | — | 48 | 1 row per month × vertical (`12 × 4` or `12 × 5`) |
| 10 | `audience_segments` | `segment_id` | — | 12 | 1 row per first-party travel intent segment |
| 11 | `search_booking_demand` | `demand_id` | `segment_id` | 144 | 1 row per segment × month (`12 × 12`) |
| 12 | `campaigns` | `campaign_id` | `opp_id`, `account_id`, `segment_id` | 55 | 1 row per signed media campaign |
| 13 | `creative_asset_requirements` | `asset_id` | `campaign_id` | 220 | 4 launch requirements per campaign (`creative_spec`, `tracking_pixel`, `landing_url`, `brand_approval`) |
| 14 | `campaign_launch_events` | `event_id` | `campaign_id` | 180 | 1 row per signed-to-live milestone transition |
| 15 | `campaign_delivery_daily` | `delivery_id` | `campaign_id`, `segment_id` | ~2,100 | 1 row per active campaign × delivery week (impressions, clicks, conversions, spend, attributed booking value) |
| 16 | `product_opportunities` | `product_opp_id` | — | 12 | 1 row per RICE-scored roadmap opportunity |
| 17 | `customer_feedback` | `feedback_id` | `account_id`, `product_opp_id` (nullable) | 35 | 1 row per advertiser/field feedback submission |

---

## 2. Planted Commercial Scenarios (Coherent Analytical Signals)

To ensure SQL queries, dashboards, and AI recommendations surface genuine, verifiable commercial insights rather than flat random noise, the deterministic generator plants five coherent scenarios:

1. **Signed-to-Live Bottleneck in Hotel & Resort Vertical:**
   - Hotel & Resort campaigns exhibit a significantly longer signed-to-live cycle (~15–19 median days vs. ~7–9 days for Airlines & Travel Fintechs), driven primarily by overdue `creative_spec` and `tracking_pixel` readiness items.
2. **Untapped High-Intent Destination Search Spikes (Demand Gen Targets):**
   - Six Tier-A DMO and Resort accounts (e.g., *Visit Cascadia Tourism*, *Solstice Resorts Group*, *Alpenglow Mountain Destinations*) align with audience segments showing >35% YoY search demand growth while having zero active campaigns—surfacing cleanly as top ICP targets with verifiable `[SIG-xxx]` citations.
3. **High-ROAS Advertiser Expansion Pool:**
   - Five active advertisers consistently achieve >4.0× closed-loop ROAS and ≥92% budget realization, creating a clear, quantifiable Q1 upsell/expansion queue.
4. **Statistical Rigor & Causal Nuance in Growth Experiments:**
   - `EXP-001` (Randomized Email — First-Party Search Signal Hook): Statistically significant positive lift (`p < 0.05`, adequate sample → **Scale**).
   - `EXP-002` (Randomized LinkedIn — Video vs. Benchmark Card): Underpowered / CI crosses zero (`p > 0.05` → **Iterate**).
   - `EXP-003` (Randomized Email — Generic Discount Subject Line): Statistically significant negative lift → **Stop**.
   - `EXP-004` (Observational Event — TravelTech Summit Booth vs. Non-Attendees): Marked `observational` so causal lift claims are programmatically blocked regardless of raw difference.
5. **Revenue-Linked Product Operations Loop:**
   - Four distinct high-value advertiser accounts report recurring friction with manual creative spec checks and missing self-serve pacing alerts (`OPP-PROD-01`), representing over `$350K` in combined open pipeline + trailing 12-month spend.
   - One urgent reporting pixel outage (`FB-M012`) triggers `ESCALATE NOW`.
   - Two intentionally vague feedback items trigger `needs_clarification` with specific follow-up questions.

---

## 3. BigQuery & DuckDB Type Compatibility Conventions

- All primary/foreign keys are `STRING` (`VARCHAR` in DuckDB).
- All dates use ISO-8601 `DATE` (`YYYY-MM-DD`); timestamps use `TIMESTAMP` (`YYYY-MM-DD HH:MM:SS`).
- Monetary columns use `FLOAT64` (`DOUBLE` in DuckDB) rounded deterministically to 2 decimal places.
- Booleans use standard SQL `BOOLEAN` (`TRUE`/`FALSE`).
- Canonical SQL queries in `sql/bigquery/*.sql` use BigQuery Standard SQL (`SAFE_DIVIDE`, `DATE_DIFF`, `COALESCE`, CTEs, window functions). A thin DuckDB compatibility layer defines `SAFE_DIVIDE` and standardizes `DATE_DIFF(end, start, DAY)` so the exact analytical logic achieves 100% numeric parity between DuckDB and BigQuery.
