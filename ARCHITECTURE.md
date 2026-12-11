# ARCHITECTURE: Who Needs the Nudge?

This project is deliberately **SQL-first**: feature engineering lives in dbt models on DuckDB; Python only handles statistics and modeling. That makes it different from the Python-heavy Phantom Demand project.

## 1. Pipeline overview
```mermaid
flowchart LR
    A[ods.ai / sklift / HF mirror<br/>X5 RetailHero CSVs] --> B[Load to DuckDB<br/>raw schema]
    B --> C[dbt staging<br/>clean, type, dedupe]
    C --> D[dbt intermediate<br/>transactions, client-category]
    D --> E[dbt marts<br/>customer_features, experiment_units]
    E --> F[Experiment analysis<br/>SRM, balance, ATE, CUPED]
    E --> G[Uplift models<br/>S/T/X, class transform, forest]
    G --> H[Evaluation<br/>Qini, uplift@30, deciles]
    H --> I[Targeting policy<br/>profit curve, budget]
    F & H & I --> J[dbt/duckdb export<br/>dashboard star schema]
    J --> K[Power BI / Tableau]
    F & I --> L[Decision memo + experiment plan]
```

## 2. Repo layout
```
p2-promo-uplift-targeting/
├── README.md  PRD.md  DATA.md  ARCHITECTURE.md  DESIGN.md  TASKS.md  MEMORY.md
├── Makefile
├── pyproject.toml
├── configs/config.yaml             # paths, split seed, cost assumptions, model params
├── data/                           # gitignored
│   ├── raw/                        # CSVs
│   └── warehouse.duckdb            # DuckDB database
├── nudge_dbt/                      # dbt project (dbt-duckdb adapter)
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/
│   │   │   ├── stg_clients.sql
│   │   │   ├── stg_purchases.sql
│   │   │   ├── stg_products.sql
│   │   │   ├── stg_uplift_train.sql
│   │   │   └── _staging.yml        # sources + tests
│   │   ├── intermediate/
│   │   │   ├── int_transactions.sql        # one row per transaction
│   │   │   ├── int_client_category_spend.sql
│   │   │   └── int_client_time_patterns.sql
│   │   └── marts/
│   │       ├── customer_features.sql       # one row per client
│   │       ├── experiment_units.sql        # train clients + features + treatment + target
│   │       └── _marts.yml
│   ├── macros/                     # e.g. safe_divide, date_diff_days
│   └── tests/                      # custom singular tests (no post-campaign leakage)
├── src/nudge/
│   ├── load.py                     # CSV -> DuckDB raw schema
│   ├── experiment.py               # SRM, SMD balance, ATE + CI, bootstrap, CUPED
│   ├── segments.py                 # segment-level lift with CIs
│   ├── uplift_models.py            # S/T/X learners, class transformation, forest
│   ├── evaluate.py                 # Qini, uplift@k, decile tables
│   ├── policy.py                   # profit curve, budget optimizer, sensitivity
│   ├── power.py                    # sample size / MDE for next experiment
│   ├── export.py                   # dashboard tables (CSV/Parquet)
│   └── sql_agent/                  # add-on: Text-to-SQL agent
│       ├── schema_context.py       # builds table/column docs from dbt _marts.yml
│       ├── guardrails.py           # sqlglot validation, allowlist, LIMIT, masking
│       ├── graph.py                # LangGraph: plan → generate → validate → execute → check → explain
│       ├── api.py                  # FastAPI endpoint the Next.js app calls
│       └── eval/                   # questions.yaml (gold SQL), attacks.yaml, run_eval.py
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_experiment_readout.ipynb
│   └── 03_uplift_and_policy.ipynb
├── dashboard/
│   ├── nudge.pbix                  # or Tableau workbook / link
│   └── screenshots/
├── web/                            # Next.js app (Node.js 26 LTS): "Ask the campaign data" + campaign summary pages
│   ├── app/ask/page.tsx            # question box, SQL shown, result table, explanation
│   ├── app/api/ask/route.ts        # proxies to the Python agent API
│   └── package.json  .nvmrc
├── reports/
│   ├── decision_memo.md
│   └── next_experiment_plan.md
├── tests/
│   ├── test_experiment.py
│   ├── test_evaluate.py
│   └── test_policy.py
└── .github/workflows/ci.yml        # dbt build on sample + pytest
```

## 3. Tech stack
| Layer | Choice | Why |
|---|---|---|
| Warehouse | DuckDB | Handles 45.8M rows on a laptop; free |
| Transform | dbt-core + dbt-duckdb | Industry-standard analytics engineering; tests + docs + lineage |
| Stats | scipy, statsmodels | Proportion tests, regression-based CUPED |
| Uplift | scikit-uplift (metrics, class transformation), CausalML (meta-learners, uplift forest) | Mature, documented |
| Base learner | LightGBM | Fast on 200k rows |
| Explainability | SHAP | "Who responds and why" |
| BI | Power BI Desktop (Windows) or Tableau Public / Looker Studio | Tools named in Indian analyst job posts |
| Quality | sqlfluff (SQL lint), ruff, pytest | Clean repo signal |
| Text-to-SQL (add-on) | LangGraph + Ollama / free LLM API + sqlglot (Python, behind FastAPI) + Next.js UI on Node.js 26 LTS | Agent loop with retries; SQL parsing for safety; ₹0 |

## 3a. Text-to-SQL agent (add-on)
```mermaid
flowchart TD
    Q([question]) --> S[scope_check<br/>in-scope? else refuse]
    S --> C[schema_context<br/>relevant marts + column docs from dbt]
    C --> G[generate_sql]
    G --> V{validate<br/>sqlglot: SELECT only,<br/>allowlisted tables/columns}
    V -->|unsafe| B[block + log]
    V -->|invalid & retries<2| G
    V -->|ok| L[add LIMIT + timeout]
    L --> X[execute<br/>read-only connection]
    X -->|error & retries<2| G
    X --> M[mask sensitive columns]
    M --> E[explain result<br/>+ show SQL]
    E --> Z([answer])
    B --> Z
```
Safety layers, outermost first: (1) read-only DuckDB connection (`read_only=True`), (2) parser validation, (3) allowlist of mart tables/columns, (4) LIMIT + timeout, (5) output masking, (6) refusal of out-of-scope questions. Each layer is tested on its own.

## 4. Data model
**Mart: `customer_features`** (one row per client, all from pre-campaign data)
- Profile: age_clean, age_band, gender, card_tenure_days, has_redeemed, days_issue_to_redeem
- Recency/frequency/monetary: days_since_last_txn, txn_count, txn_count_last_30d, total_spend, avg_basket, spend_trend (last 30d vs prior)
- Loyalty: regular/express points earned and spent, express_points_spent_share
- Basket mix: n_unique_products, n_unique_stores, own_brand_share, alcohol_share, top category share, category entropy
- Time habits: weekend_share, evening_share, avg_days_between_txns

**Mart: `experiment_units`** = uplift_train ⨝ customer_features (+ split column: train/valid/test 60/20/20, stratified by treatment × target, fixed seed)

**Dashboard star schema** (export)
- `fact_customer_scores`: client_id, split, treatment, target, uplift_score per model, decile, quadrant, selected_by_policy
- `dim_customer`: client_id + segment attributes
- `agg_deciles`, `agg_segments`, `agg_profit_curve`, `agg_experiment_summary`

## 5. Leakage guardrails
- All features come from `purchases` (pre-communication by definition). A dbt singular test asserts `max(transaction_datetime) < campaign_start` (set campaign_start once confirmed; record in MEMORY.md).
- Split is created once in dbt with a fixed seed; models never see test rows during tuning.
- Treatment flag never used as a feature except where the method requires it (S-learner).

## 6. Testing
| Test | Checks |
|---|---|
| dbt generic tests | unique/not_null keys, accepted_values for flags, relationships |
| dbt singular tests | no post-campaign rows; one row per client in marts |
| test_experiment | SRM on known balanced/unbalanced inputs; CUPED never increases variance on test data |
| test_evaluate | Qini of perfect ranking > random ≈ 0 |
| test_policy | Profit at 0% targeting = 0; budget constraint respected |

## Frontend standard (all apps)
- **Runtime:** Node.js 26 LTS (current Active LTS). Pin with `.nvmrc` (`26`) and `"engines": {"node": ">=26"}` in `package.json`; CI uses `actions/setup-node` with `node-version: 26`.
- **Framework:** Next.js (App Router) + TypeScript; Tailwind CSS + shadcn/ui; Recharts for charts.
- **Package manager:** pnpm.
- **Python ↔ Node boundary:** Python does data, models and agents. It either **exports** small Parquet/JSON files that the Next.js app reads with `@duckdb/node-api` (read-only) in route handlers, or **serves** a FastAPI endpoint the app calls (agents, voice).
- **Hosting (free):** Next.js on Vercel's free tier; any Python API locally for demos, or on a free container host if a live link is needed.
- **Quality:** ESLint + TypeScript strict mode; Playwright smoke test for the main page in CI.
