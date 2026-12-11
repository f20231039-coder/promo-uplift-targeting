# Design: Who Needs the Nudge? (whole project)

Date: 2026-12-11 · Status: draft for approval

This document turns the existing project docs into one buildable design. The detailed spec already lives in
[PRD.md](../../../PRD.md), [DATA.md](../../../DATA.md), [ARCHITECTURE.md](../../../ARCHITECTURE.md),
[DESIGN.md](../../../DESIGN.md), [TASKS.md](../../../TASKS.md) and [MEMORY.md](../../../MEMORY.md).
Where this document and those differ, **this document wins** (it records decisions made after they were written).

## 1. Intent

A portfolio project aimed at hiring managers for analyst / analytics-engineering roles (Indian quick-commerce and
food-delivery companies are the framing). It must show, with real data and honest numbers:
SQL at scale (dbt on DuckDB over 45.8M rows), correct experiment analysis (SRM, balance, ATE, CUPED),
causal thinking (uplift models evaluated properly) and a business recommendation a marketing head can act on in two minutes.

The data is X5 RetailHero: a real randomized advertising-SMS experiment (200,039 labelled customers, ~50/50 split).

## 2. Goals, non-goals, anti-goals

**Goals:** everything in PRD §5, F1–F19, built in the stage order below. F16 (Hillstrom) and the TASKS.md "Stretch"
list are optional and come last.

**Non-goals** (from PRD §4): no synthetic data, no claims about discount size, no real-time serving, no evaluation on `uplift_test`.

**Anti-goals** (would make the project a failure even if the code runs):
- Any number in README, memo or dashboard that was not produced by the pipeline (placeholders are fine; invented numbers are not).
- Leakage: any feature built from data at or after the campaign, or test rows used during tuning.
- Over-claiming: presenting noisy segment differences or model gains without CIs / comparison to random.
- Money shown as rupees or costs presented as data rather than labelled assumptions.
- Feature engineering done in pandas instead of dbt (breaks the "SQL-first" story).

## 3. Constraints (this machine and data)

| Constraint | Consequence |
|---|---|
| **₹0 setup (user's requirement)** | Free tools only: open-source packages, dbt-core (not dbt Cloud), Power BI Desktop without Pro (`.pbix` + screenshots; Tableau Public fallback), local Ollama, free GitHub/Actions. Any hosted LLM option must be a free tier and never the default. No step needs a credit card. |
| Windows 11, 16 GB RAM, 8 cores, 194 GB free on D: | DuckDB must stream from disk; never load all of `purchases` into pandas. Set DuckDB `memory_limit` (e.g. 8GB) and `threads` in the dbt profile. |
| System Python is 3.13 only; `uv` 0.12 installed | Project pins **Python 3.11** via `uv` (`.python-version`, `uv sync`). |
| No `make` installed | Keep the `Makefile` (README, CI on Linux). Install GNU make on Windows via `winget install ezwinports.make` at setup (ask the user before installing). Every Makefile target must be a thin wrapper over `uv run ...` / `dbt ...` so it can also be run by hand. |
| Node 24, no pnpm | Only needed in Stage 6. Install Node 26 LTS + pnpm (via corepack) at the start of Stage 6. |
| Power BI Desktop not installed; a `.pbix` can't be authored by code | Claude produces export tables + a page-by-page build guide; the user installs Power BI Desktop and assembles the 4 pages (~1 hour). Tableau Public remains the fallback. |
| Not a git repo | `git init` at Stage 0; `.gitignore` covers `data/`, `*.duckdb`, `.venv/`, `node_modules/`, dbt `target/` and `logs/`. |
| HF mirror moved | Source is `pytorch-lifestream/retailhero-uplift` (files under `data/*.csv.gz`; purchases 609 MB). Update DATA.md and TASKS.md. |

## 4. Approaches considered

**Build order**
1. **Stage by stage with checkpoints (chosen by the user).** Follow TASKS.md order; each stage is finished and tested before
   the next; real numbers recorded in MEMORY.md at each checkpoint so later stages adapt to what the data shows.
   Trade-off: nothing demo-able until Stage 5.
2. Thin end-to-end slice first, then deepen. Rejected: builds twice, and rough early numbers risk being quoted.

**Data loading** (Claude's call)
1. **Download the gzipped CSVs from the HF mirror; DuckDB `read_csv` them straight into a `raw` schema (chosen).** Fast, low memory, includes `products`.
2. `sklift.datasets.fetch_x5()` → pandas → DuckDB. Rejected: 6–8 GB of RAM for purchases, and it has no products table. Kept only as a cross-check of row counts if useful.

**Uplift library** (Claude's call)
1. **CausalML + scikit-uplift with LightGBM base learners (chosen, per ARCHITECTURE.md).**
2. Fallback if CausalML will not install on Windows / Python 3.11: scikit-uplift (S, T, class transformation) + a hand-written
   X-learner on LightGBM + EconML `CausalForestDML` for the forest. Same score column names either way.

## 5. Decisions already made (do not reopen)

- Everything in MEMORY.md "Non-negotiable rules" and "Decisions" tables.
- Stage-by-stage build (above).
- Repo root is the current folder (`D:\Data Analysis Projects\Coupon targeting with uplift modeling`), not a new `p2-promo-uplift-targeting/` folder; the layout in ARCHITECTURE.md §2 applies inside it.
- Python package lives at `src/nudge/`; dbt project at `nudge_dbt/`; DuckDB file at `data/warehouse.duckdb`.
- Split: 60/20/20 train/valid/test, stratified by treatment × target, assigned in dbt deterministically from a hash of `client_id` and a seed in `configs/config.yaml` (no Python randomness), so it is reproducible and lives in SQL.
- Profit uses observed uplift per decile on the test split, not model predictions alone.
- *(Claude's call, from review)* **Choose on valid, report on test.** The best model, its hyperparameters and the recommended
  targeting share are all selected on the validation split; the test split is scored once and only for reporting
  (Qini, uplift@30%, deciles, profit curve). This keeps the headline profit number unbiased.
- **"Clearly beats random"** *(revised 2026-12-11, user approved)*: on test, the bootstrap (1,000) 95% CI of Qini AUC
  excludes 0 **and** the model is not significantly worse than the S-learner (paired-bootstrap CI of the Qini difference
  has upper bound ≥ 0). The original "Qini above the S-learner" rule turned out to be a coin flip, because the learners
  tie on X5. If it fails: the policy uses Stage 3 segment rules and the dashboard/memo carry an explicit caveat.
- **Model selection** *(revised 2026-12-11)*: tune and choose by 3-fold CV on train+valid (test untouched), refit on
  train+valid, score test once. Non-test rows carry out-of-fold scores, so "choose on valid" steps use honest predictions.
  Candidate `ensemble` = mean predicted uplift of the two best CV learners.
- *(Claude's call, from review)* **No X5 rows are committed to git.** CI runs ruff, sqlfluff, `dbt parse`/`compile` and pytest
  (pytest uses small hand-built frames). The full `dbt build` runs locally. Creating a GitHub remote and pushing is asked of the user at Stage 5.
- Frontend (Stage 6 only): Next.js App Router + TypeScript, Node 26 LTS, pnpm, Tailwind + shadcn/ui, Recharts.

## 6. Stages, checkpoints and "done when"

Each stage ends with: tests passing, MEMORY.md Status/Log/Results updated with real numbers, a git commit.

**Checkpoints (user's decision):** the builder continues from stage to stage without waiting, **except** when an adaptation
rule fires (SRM fails or several |SMD| > 0.1; ATE CI includes 0; no model clearly beats random) or the data contradicts
the docs in a way that changes what gets built. Then the builder stops, reports the numbers, and asks before continuing.
Steps that need the user's hands or consent also pause: installing software (make, Node 26), building the `.pbix`, creating a GitHub remote / pushing.

**Stage 0 – Setup.** git init, `.gitignore`, `pyproject.toml` (uv, Python 3.11), `configs/config.yaml`, `dbt init nudge_dbt` with a
duckdb profile in-repo (`nudge_dbt/profiles.yml`, path relative to repo), Makefile, ruff + sqlfluff + pytest config.
*Done when:* `uv sync` and `dbt debug` pass on a fresh clone.

**Stage 1 – Load + staging + EDA.** `load.py` downloads the 5 CSVs (skip sample submission) to `data/raw/` with size check and
skip-if-present, then creates `raw.*` tables via DuckDB. Record row counts, products columns, max `transaction_datetime`,
age distribution → MEMORY.md. Staging models + `_staging.yml` tests (DATA.md §Validation 1–6). `01_eda.ipynb` runs SQL on DuckDB.
*Done when:* `dbt build --select staging` is green and the MEMORY.md blanks (products columns, as-of date, age rule) are filled.

**Stage 2 – Marts + experiment readout.** Intermediate models and marts per ARCHITECTURE.md §4; singular tests (no post-campaign
rows, one row per client). `experiment.py`: SRM, SMD table, ATE (normal + 1,000 bootstrap), CUPED + regression-adjustment cross-check.
`02_experiment_readout.ipynb`. *Checkpoint numbers:* SRM p, ATE pp with CI, CUPED variance reduction.
*Adaptation rule:* if SRM fails or several |SMD| > 0.1, stop and investigate before any modelling; if the ATE CI includes 0, the
story becomes "the average effect is ~0, so targeting matters even more" and the memo must say so.

**Stage 3 – Segments + uplift models + evaluation.** `segments.py` (lift by segment with CIs, Benjamini–Hochberg). Five models
(S, T, class transformation, X, forest) on LightGBM, light tuning on valid, frozen, scored once on test. `evaluate.py`: Qini AUC,
uplift@30%, decile table, calibration. *Checkpoint numbers:* best model, Qini AUC, uplift@30% vs random.
*Adaptation rule:* if no model clearly beats random on test (decile bars not falling, Qini AUC CI overlapping 0), report that honestly
and base the policy on segment rules from Stage 3 instead of a model.

**Stage 4 – Policy + quadrants + SHAP + next experiment.** Quadrants and profiles; `policy.py` profit curves for send-all / random /
response-model / uplift-model, budget optimizer, sensitivity grid (margin 15–30% × SMS cost low/mid/high from config); SHAP on the
best model; `power.py` + `reports/next_experiment_plan.md`; `03_uplift_and_policy.ipynb`.
*Checkpoint numbers:* recommended targeting share, profit vs send-to-all at default assumptions.

**Stage 5 – Export, dashboard, memo, launch.** `export.py` writes the star schema (ARCHITECTURE.md §4) as Parquet + CSV to
`dashboard/data/`. `dashboard/BUILD_GUIDE.md`: per page, the tables, fields, visuals, takeaway titles and colors (DESIGN.md B).
User builds the `.pbix` and screenshots. `reports/decision_memo.md` + PDF, README Results with real numbers and caveats,
`dbt docs generate` lineage screenshot, GitHub Actions CI (lint + `dbt parse`/`compile` + pytest; see §5, no data in git).
*Done when:* a non-technical reader can make the decision from memo + dashboard.

**Stage 6 – Text-to-SQL add-on.** Per ARCHITECTURE.md §3a and DESIGN.md A9; eval set of 50 normal + 15 unsafe questions with gold SQL.
LLM: Ollama with a 7–8B code-capable model locally (fits 16 GB), behind a provider switch so a free hosted API can be used instead;
the eval reports which model was used. **Local demo only (user's decision):** no Vercel deployment and no hosted API; the
Next.js "Ask" page runs locally against the local FastAPI + read-only DuckDB, shown via screenshots and the demo video.
The "campaign summary pages" in ARCHITECTURE.md are out of scope (the BI dashboard covers them).
*Done when:* eval table published, 100% of unsafe questions blocked.

**Stretch.** Hillstrom robustness run, EconML causal forest with CIs, blog post.

## 7. Cost assumptions (config defaults, all labelled "assumption")

- Margin: 20% of average basket (`purchase_sum` per transaction, pre-campaign), grid 15/20/25/30%.
- SMS cost: low/mid/high as ₽ (original) values set in `config.yaml`; defaults chosen at Stage 4 relative to average basket
  so the decision visibly changes somewhere in the grid; the chosen values and reasoning go in MEMORY.md Decisions.

## 8. Left to the builder

- Exact feature list beyond ARCHITECTURE.md §4, LightGBM hyperparameters, bootstrap implementation details.
- Age cleaning thresholds (document the rule in MEMORY.md).
- Category level used for category share / entropy (pick from products columns once seen).
- Notebook presentation, chart styling within DESIGN.md colors.
- Unit-test fixtures for `tests/` (small hand-built frames are fine for testing functions; they are not "data").
- Exact Ollama model choice in Stage 6.
