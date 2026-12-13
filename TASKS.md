# TASKS: Who Needs the Nudge?

Estimated: 5 weeks part-time (~12–15 hrs/week). Tick boxes as you go and update MEMORY.md at the end of each session.

## Week 0: Setup (2–3 hrs)
- [ ] GitHub repo (pending user OK) · [x] docs, `.gitignore` (data/, *.duckdb)
- [x] `pyproject.toml` (dbt-duckdb, scikit-uplift, causalml, lightgbm, statsmodels, shap, sqlfluff)
- [x] `dbt init nudge_dbt` with duckdb profile pointing to `data/warehouse.duckdb`
- [x] Makefile targets: setup, data, build, analyze, export, test
- **Done when:** `dbt debug` passes on a fresh clone

## Week 1: Load + staging + EDA
- [x] `load.py`: download via `fetch_x5()`; products.csv from HF mirror `pytorch-lifestream/retailhero-uplift`; load into DuckDB `raw` schema
- [x] Record row counts, products columns and **max transaction date** in MEMORY.md
- [x] Staging models: `stg_clients` (age cleaning rules), `stg_purchases`, `stg_products`, `stg_uplift_train`
- [x] Source + generic tests in `_staging.yml`
- [x] `notebooks/01_eda.ipynb` using SQL queries on DuckDB
- **Done when:** `dbt build --select staging` passes all tests

## Week 2: Feature marts + experiment readout
- [x] Intermediate models: `int_transactions` (one row per txn; `purchase_sum` not double-counted), `int_client_category_spend`, `int_client_time_patterns`
- [x] Marts: `customer_features`, `experiment_units` (with stratified split column)
- [x] Singular test: no post-campaign data; one row per client
- [x] `experiment.py`: SRM, SMD balance table, ATE + CI, bootstrap, CUPED (+ regression adjustment cross-check)
- [x] `notebooks/02_experiment_readout.ipynb`
- **Done when:** readout answers "was the test valid, and what was the true lift?" with CIs

## Week 3: Segments + uplift models
- [x] `segments.py`: lift by segment with CIs + multiple-comparison correction
- [x] `uplift_models.py`: S, T, class transformation, X-learner, uplift forest (LightGBM base)
- [x] Light tuning on validation split; freeze models
- [x] `evaluate.py`: Qini AUC, uplift@30%, decile table, calibration (on test split)
- **Done when:** model comparison table + decile chart exist; best model beats random clearly

## Week 4: Policy + experiment plan
- [x] Quadrant assignment + quadrant profiles
- [x] `policy.py`: profit curves for send-all / random / response-model / uplift-model; budget optimizer; sensitivity grid
- [x] SHAP on best model: top drivers of uplift
- [x] `power.py` + `reports/next_experiment_plan.md`
- [x] `notebooks/03_uplift_and_policy.ipynb`
- **Done when:** a single recommended targeting share with expected profit under stated assumptions

## Week 5: Dashboard, memo, launch
- [x] `export.py`: star-schema tables for BI
- [ ] Build 4 dashboard pages per DESIGN.md (Power BI or Tableau Public)
- [ ] Screenshots + publish (Tableau Public link, or .pbix + screenshots in repo)
- [x] `reports/decision_memo.md` (1 page) + PDF export
- [x] README Results with real numbers + caveats
- [x] `dbt docs generate`; screenshot of lineage graph for README
- [x] CI: ruff + sqlfluff + dbt parse + pytest (non-data) on GitHub Actions; dbt build + data tests run locally (X5 data is never committed)
- [ ] Record 2-minute demo; write resume bullet (template in MEMORY.md)
- **Done when:** someone non-technical can read the memo and dashboard and make the decision

## Week 6 (add-on): Text-to-SQL agent with guardrails
- [ ] `schema_context.py` from dbt `_marts.yml` (add column descriptions if missing)
- [ ] `guardrails.py`: sqlglot SELECT-only check, allowlist, LIMIT, timeout, masking + unit tests per layer
- [ ] LangGraph agent (scope check → context → generate → validate → execute → explain) with max 2 retries
- [ ] Read-only DuckDB connection for the agent
- [ ] Write 50 normal + 15 unsafe eval questions with gold SQL/results
- [ ] Run eval; fix top failures; record accuracy, block rate, false blocks in MEMORY.md
- [ ] FastAPI endpoint for the agent; Next.js (Node.js 26 LTS) "Ask the campaign data" page showing answer + SQL + table; README results line
- **Done when:** eval table published and every unsafe question is blocked

## Stretch
- [ ] Re-run pipeline on Hillstrom (`fetch_hillstrom()`) as robustness check
- [ ] Causal forest via EconML with confidence intervals on individual effects
- [ ] Blog post: "Stop sending coupons to people who'd buy anyway"
