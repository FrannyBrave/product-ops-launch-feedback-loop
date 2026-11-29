# Stage 6 Remediation Log

This log covers the remediation of findings F-01 to F-21 from the Stage 6 independent technical, commercial and
product review. Scope: correctness and publication readiness. No new features were added.

**Constraints observed:**
- No paid Claude calls, no BigQuery requests, and no cloud billing changes.
- Every preserved Stage 4 artifact is byte-identical to `eb5d859`, checked by `python -m evals.verify_frozen_artifacts` against `evals/frozen_artifact_hashes.json`.
- **The hosted Render demo still runs the pre-remediation commit `1ce38b5`.** It must be redeployed manually and retested before the hosted app can be called fixed.

## Finding status

| ID | Status | Change (key files) |
|---|---|---|
| F-01 Q4 coverage | **Fixed** | `sql/bigquery/01_…sql` v2 counts only Q4-closing qualified pipeline. It reports coverage against the full Q4 target (**0.155x**) and the remaining Q4 gap (**0.209x**), and shows post-Q4 (\$1.516M) and overdue pipeline separately. The superseded definition gave 0.85x. Dashboard, API, docs and the independent checker were updated. Regression test injects a 2027 deal. |
| F-02 Statistics | **Fixed** | `backend/engines/experiments.py`: no adequacy cap; one 6 pp planning MDE; Newcombe lift CI bounded to [-1, 1]; Fisher exact when an expected cell count < 5; strict integer counts; design allowlist that fails closed; no verdict for running tests; relative lift `None` at zero control rate; per-arm vs. lift intervals labelled; SRM check; documented limitations. Checked against published reference values (Newcombe 1998; Fisher tea-tasting). The registry now has **0 Scale** (EXP-001/005/008 are significant but underpowered), 1 Stop, 2 running, 2 observational. |
| F-03 Evaluation claims | **Fixed (docs/UI)** | README, EVALUATION_SUMMARY, case study and demo script report tier results as agreement with the supplied deterministic tier, give escalation/clarification base rates, and stop double-counting routing. Historical artifacts unchanged. |
| F-04 Temperature | **Fixed (erratum)** | `docs/EVALUATION_ERRATA.md` E-1. The frozen config is unchanged. Future live calls send `temperature` explicitly (default 0.0). |
| F-05 Commercial recs | **Fixed (post-hoc)** | `evals/reviews/stage6_posthoc_assessment.json`: 3/3 keyword checks vs. **1/3** substantively grounded. `evals/scoring_v2.py` detects invented numbers and undeliverable-budget recommendations. |
| F-06 Media brief | **Fixed** | The brief states requested, deliverable and unspendable budget; ROAS is computed on deliverable spend. The tool is relabelled as a deterministic template (no AI). |
| F-07 Forecast | **Fixed** | `sql/bigquery/09_…sql` v2 keeps delivered spend and weighted open bookings as separate series, removes the "projected total", and includes 2027 months flagged `within_target_period = false`. |
| F-08 Filters | **Fixed** | Win rate and median cycle follow the vertical filter (Hotel & Resort 18/20 = 90%, median 31d). Unknown verticals return 422. Parametrized tests cover all 5 verticals. |
| F-09 Sessions | **Fixed** | Server-issued `token_urlsafe(32)` IDs only. Client-chosen or unknown IDs and the `X-Session-Id` header are ignored. No session ID in any response body. Reset rotates the ID. Cookies are HttpOnly, Secure and SameSite=Lax. |
| F-10 Resources | **Fixed** | Path IDs validated against records; bounded per-session collections; 64 KiB body limit before buffering (413, including chunked bodies); 120 actions/min per session; 60 new sessions/min globally; ≤300 sessions; 2 h idle / 8 h absolute TTL; read-only requests allocate nothing. |
| F-11 Citations | **Fixed (wording)** | Validator docstring, errata E-6, README: described as an ID/format check. |
| F-12 Signed-to-live | **Fixed** | KPI labelled "launched only", with outstanding count, oldest age, and the count older than the launched average. The hard-coded "Hotel 18.3d" note is replaced by derived data. |
| F-13 Scenario labels | **Fixed** | Labels are generated from the multipliers (≈ −30% / +37% conversions per \$). |
| F-14 NaN/Infinity | **Fixed** | `allow_inf_nan=False` on all floats. A sanitized 422 handler never echoes raw input. |
| F-15 ROAS fallback / "trailing" | **Fixed (API/UI/docs)** | `benchmark_basis` / `roas_basis_note` on segments; exposure defined as dataset-window spend. SQL `07` and `10` are unchanged, so they keep their verified status. |
| F-16 Release provenance | **Fixed** | `validation_summary` comes from the actual output. The UI shows the provenance badge, and the hard-coded MTM-315 claim is removed. Replays report `this_request_api_cost_usd: 0`, with the capture cost under `historical_capture`. |
| F-17 Eval code | **Fixed** | Dynamic denominators in `reproduce_evidence.py`; genuine schema validation (`backend/ai/schema_check.py`, applied to live calls and recorded traces); invalid dev dataset reference fixed; `scoring_v2.py` for future runs; unrecoverable historical outputs disclosed (errata E-5). The hash-bound `run_stage4_live_eval.py` is unchanged. |
| F-18 Dependencies | **Fixed** | `backend/requirements*.txt` pinned to the tested versions, with `python-dotenv` listed. OSV.dev batch scan of all 58 installed Python packages: **0 advisories**. `npm audit`: **0** (prod and dev). Pinned runtime packages have Python 3.12 Linux wheels (PyPI metadata check). The root `requirements.txt` (legacy Brightline) is left unchanged. |
| F-19 Tests rewriting evidence | **Fixed** | `run_evaluation(out_dir=…)` writes to `tmp_path` in tests. A test asserts the tracked report hash is unchanged. The working tree was clean of evidence changes after every run. |
| F-20 Runtime badge check | **Fixed** | `verification_status()` re-hashes SQL and input CSVs at runtime. Modified SQL shows "Corrected Query — Pending Renewed BigQuery Verification". `data/sql_change_register.json` records superseded and corrected hashes. |
| F-21 Housekeeping | **Fixed / deferred** | `tsconfig.tsbuildinfo` untracked and ignored; `apiFetch` header merge fixed; unsourced market statistics removed; stored vs. computed ICP tiers returned and documented; security headers (CSP etc.) added; API docs disabled when locked. **Deferred:** commit-author metadata (no history rewrite, by instruction), screenshot refresh (to do after redeploy), rate limiting by client IP (in-memory, per instance; not practical behind a shared proxy without trusted headers). |

## Verification results (local, 2026-11-29)

| Check | Result |
|---|---|
| `pytest -q tests/` | **58 passed**: 15 `test_growthpilot.py` + 2 `test_render.py` + 41 `test_stage6_remediation.py` |
| `python tests/test_render.py` (legacy Brightline) | All tests passed |
| `python -m evals.verify_commercial_math` | **9/9** independent checks pass |
| `python -m evals.verify_frozen_artifacts` | **40/40** preserved files intact |
| `python -m evals.reproduce_evidence` | Pass (ledger 40 attempts / \$0.432458; historical manifest intact; 8/10 current, 2 pending; post-hoc review reproducible) |
| `python -m evals.run_eval --mode replay --out-dir …` | All gates pass; 2 documented fixture supersessions applied |
| `tsc --noEmit` / `vite build` | Pass / pass |
| Credential scan of changed and new files | No secrets; `.env` ignored |
| Local browser check (uvicorn, locked env) | All five views render; Q4 coverage 0.15x/0.21x; Hotel filter 20 closed deals; 0 Scale verdicts; approval persists across reload; HttpOnly cookie hidden from JS; reset returns to draft; capped media plan shows deliverable/unspendable spend; release provenance badge shown; no console errors |

## Corrected SQL needing BigQuery re-verification

`01_qualified_pipeline_coverage` and `09_revenue_forecast_scenarios`. See
[`BIGQUERY_REVALIDATION_PLAN.md`](BIGQUERY_REVALIDATION_PLAN.md) (~84 MB estimated, 70 MB per-query cap,
100 MB aggregate cap, non-destructive output directory).

## Residual limitations

- Session state is in memory on one free instance. It is lost on restart, and a flood from many sources can exhaust the new-session budget (users then get HTTP 429).
- Benchmarks are tiny and author-labelled. The historical held-out run used the provider-default temperature and cannot be reproduced exactly.
- Several historical outputs (outreach text, held-out release text) were never saved and cannot be re-verified.
- No multiple-comparison, sequential or SRM-robust allocation methods beyond what is documented.
