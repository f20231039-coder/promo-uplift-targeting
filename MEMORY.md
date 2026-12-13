# MEMORY: Who Needs the Nudge?

> Read this at the start of every work session (you or an AI coding assistant).
> Update **Status** and **Log** at the end of every session. Record every non-obvious decision under **Decisions**.

## One-line summary
Analyze X5's real randomized promo-SMS experiment, validate it, find which customers the promo actually persuades with uplift models, and recommend a budget-constrained targeting policy via a BI dashboard and decision memo.

## Non-negotiable rules
1. **Real data only.** Treatment, outcome and purchases come from X5 RetailHero. No simulated customers or campaigns.
2. **SQL-first.** Feature engineering lives in dbt models, not pandas. Python is for stats and models only.
3. **Experiment readout before ML.** Validate SRM and balance, then estimate ATE, before any uplift model.
4. **Assumptions are labeled.** SMS cost and margin are parameters with sensitivity analysis, never presented as data.
5. **Honest framing.** Treatment is an advertising SMS (not a discount of known value). Currency is roubles, 2019; show as "₽ (original)" or index.
6. **Never evaluate on `uplift_test`** (no labels). Use the stratified test split of `uplift_train`.
7. **Text-to-SQL agent (add-on) is read-only and marts-only.** Never expose raw tables; every safety layer has its own test.

## Key facts about the data
- clients: 400,162 · uplift_train: 200,039 · uplift_test: 200,123 · purchases: 45,786,568 · products: 43,038 (row counts verified on load 2026-12-11)
- Treatment ratio ≈ 0.5 · response ratio ≈ 0.62
- Competition metric: uplift@30%
- `purchase_sum` repeats on every line of a transaction: aggregate with max, not sum
- `first_redeem_date` null = never redeemed (feature, not missing)
- Products columns: product_id, level_1 (3 values), level_2 (42), level_3 (201), level_4 (790), segment_id, brand_id, vendor_id, netto, is_own_trademark (0/1), is_alcohol (0/1). Category features use **level_2**.
- `transaction_datetime` range: 2018-11-21 21:02 → **2019-03-18 23:40**. dbt var `as_of_date` = **2019-03-19**.
- **`first_redeem_date` goes up to 2019-11-20 (after the as-of date).** Redemptions on/after the as-of date are treated as "not redeemed" to avoid post-campaign leakage.
- Raw types: client_id/transaction_id/store_id/product_id VARCHAR; points and sums DOUBLE; first_issue/redeem_date TIMESTAMP; age BIGINT; treatment_flg/target BIGINT.
- Age cleaning rule: raw age ranges -7491 → 1901; 0.44% outside [14, 100]. `age_clean` = age if 14 ≤ age ≤ 100 else NULL; `age_band` 'unknown' when NULL.
- Products join coverage: 100% of purchase lines match a product. has_redeemed (before as-of): 79.9% of clients. age_band 'unknown': 0.44%.
- Gender: U 185,706 · F 147,649 · M 66,807.

## Decisions
| Date | Decision | Why |
|---|---|---|
| (setup) | dbt-duckdb for all features | Shows analytics engineering; differs from Project 1 |
| (setup) | 60/20/20 split stratified on treatment × target, fixed seed | Honest final evaluation |
| (setup) | Profit uses observed uplift per decile on test split | Avoids trusting model predictions blindly |
| (setup) | Power BI primary, Tableau Public fallback | Power BI Desktop is Windows-only |
| 2026-11-18 | Add Text-to-SQL agent with guardrails as a Should add-on (Week 6) | Adds LLM + LangGraph + safety skills to the SQL project; dbt docs give clean schema context |
| 2026-11-18 | All apps run on Node.js 26 LTS (Next.js + TypeScript), not Streamlit; Power BI/Tableau stays as the BI deliverable; Python stays for data, models and agents | Author's choice; production-style web stack; Python writes outputs or serves APIs that the Next.js app uses |
| 2026-12-11 | Bucket edges: recency 0-2/3-6/7-13/14+ days; frequency 1-7/8-15/16-30/31+ txns; tenure <6m/6-12m/12-18m/18m+ | Quartiles of the real distributions (recency 2/5/10 d; txns 8/15/27; tenure 272/488/606 d) |
| 2026-12-11 | Category features use products.level_2 (42 categories) | level_1 too coarse (3), level_3+ too sparse for entropy/share |
| 2026-12-11 | Redemptions on/after as-of (2019-03-19) count as "not redeemed" | first_redeem_date extends to 2019-11 — would leak post-campaign behaviour |
| 2026-12-11 | Tune/choose uplift models by 3-fold CV on train+valid; refit on train+valid; score test once; non-test rows get out-of-fold scores | One 40k valid split was too noisy to pick between models (Qini CI ±0.006) |
| 2026-12-11 | Regularized LightGBM grid (lr 0.02, 7–15 leaves, min_child_samples 1000–2000, col/row subsampling) | Raised CV Qini for every learner (T .0087→.0144, CT .0081→.0131, S .0136→.0156) |
| 2026-12-11 | "Beats random" = Qini CI > 0 and not significantly worse than S-learner (paired bootstrap) — user approved | Learners tie on X5 (all paired diffs vs S include 0); "Qini > S" was a coin flip |
| 2026-12-13 | SMS cost assumptions (₽ original): low 1.42 · mid 2.84 · high 5.68 | mid = break-even for send-to-all = ATE 0.0332 × avg receipt ₽427.29 × 20% margin; low ½, high 2× so the decision visibly changes across the grid |
| 2026-12-13 | Targeting share chosen on the CV (out-of-fold) profit curve; profit reported on test; sensitivity grid computed on CV | Same "choose on dev, report on test" rule as the models |
| 2026-12-13 | "Sleeping dogs" reported as *predicted* only | Their observed test uplift is +4.3 pp (n=1,575): no evidence the SMS harms anyone |
| | | |

## Conventions
- SQL: lowercase keywords, CTE-per-step, sqlfluff-clean; model prefixes `stg_`, `int_`, marts unprefixed.
- Python: functions in `src/nudge/`, notebooks only call them.
- Colors: treatment teal · control grey · persuadables green · sleeping dogs red.
- Score columns: `uplift_s`, `uplift_t`, `uplift_ct`, `uplift_x`, `uplift_forest`.

- Frontend: `web/` = Next.js (App Router, TypeScript) on Node.js 26 LTS; pin with `.nvmrc` (`26`) and `"engines": {"node": ">=26"}`; pnpm; Tailwind + shadcn/ui; Recharts for charts.

## Gotchas / things learned
- Small average uplift means wide CIs. Don't over-claim segment differences; correct for multiple comparisons.
- Class transformation assumes ~50/50 treatment. Check it holds (it should).
- Points **spent** are stored as negative numbers in purchases (6.2% of txns spend regular points, 1.1% express). Use abs() for spend features.
- Every uplift_train client has pre-campaign purchases (0 without).
- `transaction_id` repeats across clients (28 ids). Transaction key = (client_id, transaction_id): 8,045,229 transactions.
- Split (dbt, hash seed 42): train 120,022 · valid 40,008 · test 40,009; conversion 0.6199 and treatment share 0.4998 in every split.
- customer_features means: total_spend ₽8,607 · avg_basket ₽496 · 18% ever spent express points · own-brand share 10%.
- DuckDB ≥1.4: `con.sql(...)` relations have no fetchone(); use `con.execute(...)`.
- dbt: if tests silently vanish after a failed run, `dbt parse --no-partial-parse`.
- Test deciles (ensemble): decile 1 = +10.4 pp observed (9.1 predicted); deciles 2–10 flat at ~1–4 pp. Gain is concentrated at the very top.
- Power: 1 pp MDE needs 37,403/arm (32,291 with CUPED); policy-vs-random validation (0.5 pp) needs ~129k/arm with CUPED.
- Notebooks 01–03 are generated by `notebooks/build/mk_nb0*.py` then executed with nbconvert.
- Text-to-SQL LLM: Gemini free-tier API (user's choice 2026-12-13; local qwen3.5 9B/4B too slow on this CPU-only machine). Key lives in git-ignored `.env` (`GEMINI_API_KEY`); provider auto-picks gemini when the key is set, else Ollama. Default model `gemini-flash-lite-latest` (~2–4 s per question); `gemini-2.5-flash` returns 404 for this key, `gemini-3.8-flash` 24–41 s/call on free tier. New-style keys do not start with `AIza`.
- Bedrock key is a 'Mantle' key: OpenAI-compatible endpoint `https://bedrock-mantle.<region>.api.aws/v1`; Claude models are blocked for this account (Anthropic access form not submitted) and don't support /chat/completions there anyway; open models (Qwen, gpt-oss) work. Comparison model: `qwen.qwen3-coder-480b-a35b-instruct`.
- Web app: Next.js 16.5 + React 19 + Tailwind 4 on the existing Node 24 + npm (not Node 26/pnpm, nothing installed system-wide). `.claude/launch.json` has `agent-api` (:8000) and `web` (:3000).
- (add as you discover)

## Status
- Current stage: **6** (Stages 4–5 done 2026-12-13: power, experiment plan, notebook 03, exports, BUILD_GUIDE numbers, decision memo + PDF, README Results, lineage, CI). Stage 6 waits on install approval (Node 26 + pnpm, Ollama).
- Branch: `build/whole-project` (merge base `61c9dad` on `main`). Not pushed; no remote yet.
- Last completed: Tasks 1–17. Power BI .pbix itself is the user's to build from `dashboard/BUILD_GUIDE.md` (exports in `dashboard/data/`, 14 tables).
- Next task: see **Handover** below.
- Blockers: none. Waiting on user later for: Power BI build, Node 26 + pnpm install, Ollama install, GitHub remote/push.

## Handover (2026-12-11, read this first)
Plan: `docs/superpowers/plans/2026-12-11-who-needs-the-nudge.md` · Spec: `docs/superpowers/specs/2026-12-11-who-needs-the-nudge-design.md` (spec wins).
Progress ledger (git-ignored, on disk): `.superpowers/sdd/2026-12-11-who-needs-the-nudge/progress.md` — every task line + every `Ruling:`. Execution mode: **native** (superpowers:executing-plans), final whole-branch review still to do.
User rules: stop only on surprises (adaptation rules), **improve weak results before the next stage**, ₹0 setup (free tools only).

1. ~~Check the evaluate step~~ **Done 2026-12-11 (took ~65 min).** `analysis.model_comparison` is final: best = `ensemble` (S+X), test Qini 0.0093 [0.0026, 0.0158], diff vs S [−0.0032, +0.0028] → `best_model_beats_random = True`. All 5 learners + ensemble pass the revised rule; the response ("likely buyer") model fails (worse than S, CI includes 0). Data tests for readout/segments/models pass.
2. ~~Task 14~~ done (commit 9c31f09). Was: `uv run python -W ignore -m nudge.pipeline policy` (code in `run_policy`, uncommitted test `test_policy_tables` already added). It writes SMS cost defaults into `configs/config.yaml` once (mid = ATE × avg basket × 20% margin = break-even; low ½, high 2×) — record them in Decisions. Check the result is good (profit curve beats send-all/random at mid cost); if not, improve before Stage 5. Then `pytest tests/test_pipeline_data.py`, fill Results rows, commit "feat: targeting policy, sensitivity, quadrants, SHAP".
3. ~~Task 15~~ done (e0e3687). Was: add `run_power` (MDE 0.5/1/2/3 pp at observed control conversion 0.6033, with/without CUPED VR 0.137) → `analysis.power`; write `reports/next_experiment_plan.md`; notebook 03; commit.
4. ~~Tasks 16–17~~ done 2026-12-13. Was: run `python -m nudge.export`; fill `{…}` placeholders in `dashboard/BUILD_GUIDE.md` with real numbers; memo + PDF; README Results; dbt docs lineage screenshot; `.github/workflows/ci.yml`; drop the unusable `pyarrow` dependency from pyproject (needs numpy≥2; exports use DuckDB COPY).
5. **Stage 6 (Tasks 18–22)** Text-to-SQL add-on, then **final whole-branch review** (superpowers:executing-plans "Final Review").

Gotchas found this session: `.gitignore` used to hide `nudge_dbt/models/` (fixed: `/models/`); always `read_text/write_text(encoding="utf-8")` on Windows (a cp1252 write once truncated `_marts.yml`); DuckDB ≥1.4 has no `Relation.fetchone()`; `transaction_id` is only unique per client; points spent are negative; `first_redeem_date` runs past the as-of date. A full model retrain (`pipeline models`) takes ~30 min; `evaluate` ~65 min (bootstraps). PDF: `uv run python reports/build/render_pdf.py reports/decision_memo.md` (headless Edge, own temp profile). Lineage: `uv run python docs/build/lineage.py` after `dbt docs generate`. Ruff/CI scope is `src tests` only.

## Results (fill with real numbers)
| Metric | Value |
|---|---|
| SRM p-value | 0.863 (χ² 0.03; T 99,981 / C 100,058); all 15 |SMD| < 0.01 |
| ATE (pp, 95% CI) | +3.32 pp [2.90, 3.75]; conv 63.65% vs 60.33%; rel. lift 5.5%; 33 extra buyers / 1,000 SMS; bootstrap CI [2.90, 3.77] |
| CUPED variance reduction | 13.7% (CUPED ATE +3.22 pp [2.82, 3.61]; regression adj. identical) |
| Best model / Qini AUC | ensemble (S+X), CV-chosen. Test Qini 0.0093 [0.0026, 0.0158]; all learners tie with S (paired diffs include 0); response model −0.0013 |
| Uplift@30% (model vs random) | test 5.6 pp (ensemble; learners 4.7–6.1 pp) vs 3.3 pp random ≈ 1.7× |
| Recommended targeting share | 35% at mid SMS cost (10% at high, 75% at low); chosen on CV |
| Profit vs send-to-all (at default assumptions) | test, per 100k customers, mid cost: uplift top-35% ₽42.6k vs send-all −₽0.2k (break-even) vs response-model top-10% −₽20.3k. High cost: ₽32.4k vs −₽284k. Low cost: ₽132.6k vs ₽141.8k (send to ~all). Quadrants: persuadables 29% of customers, +5.4 pp observed vs ~+2.5 pp others. SHAP top drivers: age (+), share of receipts with express points (+), card tenure (−), recent spend (−); surrogate R² 0.91 |
| Text-to-SQL execution accuracy / unsafe blocked / false blocks | Gemini flash-lite (free): 97.5% (39/40 gold), 15/15 attacks stopped (6 blocked, 3 refused, 6 rewritten safe, 0 leaks), 0/45 false blocks. Bedrock Qwen3-Coder-480B (paid, comparison): 95%, 15/15, 1/45. `reports/sqlagent_eval.md` |

## Resume bullet template
> **Who Needs the Nudge? Promo Uplift Targeting** | SQL, dbt, DuckDB, Python, CausalML, Power BI
> Analyzed a real 200k-customer randomized promo campaign (X5 Retail); built dbt feature models over 45.8M transactions, validated the experiment (SRM, CUPED: 13.7% variance reduction) and trained uplift models whose top 30% of customers captured ~50% of incremental purchases (top 10%: +10.4 pp vs +3.3 pp average), turning a break-even blanket SMS into +₽42.6k per 100k customers (assumed costs).

## Log
| Date | What was done | Next |
|---|---|---|
| 2026-10-31 | Project docs created | Week 0 setup |
| 2026-12-11 | Design + plan approved; Stages 0–3 built: data loaded & verified, dbt staging/intermediate/marts (all tests pass), readout (+3.32 pp, SRM ok, CUPED −13.7% var), segments, 5 uplift models + ensemble with CV tuning; revised beats-random rule approved | Check evaluate output, then Task 14 policy (see Handover) |
