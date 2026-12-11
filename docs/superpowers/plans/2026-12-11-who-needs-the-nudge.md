# Who Needs the Nudge? Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the whole X5 promo-uplift project: dbt feature marts over 45.8M real purchases, a validated experiment readout, five uplift models evaluated honestly, a budget-constrained targeting policy, dashboard exports + memo, and a guarded Text-to-SQL add-on (local demo).

**Architecture:** Raw gzipped CSVs → DuckDB `raw` schema → dbt (staging → intermediate → marts, all features in SQL) → Python (`src/nudge/`) for statistics and models, which writes every result table to a DuckDB `analysis` schema → `export.py` writes dashboard tables from `analysis` → Power BI (assembled by the user). The add-on agent reads only marts + `analysis` through a read-only connection.

**Tech Stack:** Python 3.11 (uv), DuckDB, dbt-core + dbt-duckdb, pandas, scipy, statsmodels, LightGBM, scikit-uplift, CausalML (fallback EconML), SHAP, pytest, ruff, sqlfluff. Add-on: LangGraph, sqlglot, FastAPI, Ollama; Next.js (App Router, TS) on Node 26 LTS + pnpm.

**Spec:** [docs/superpowers/specs/2026-12-11-who-needs-the-nudge-design.md](../specs/2026-12-11-who-needs-the-nudge-design.md) (wins over the root docs where they differ). Also read PRD.md, DATA.md, ARCHITECTURE.md, DESIGN.md, MEMORY.md in the repo root.

## Global Constraints

- **₹0 setup (user's requirement).** Only free tools and services: open-source Python/Node packages, DuckDB, dbt-core (not dbt Cloud), Power BI **Desktop** (no Pro licence, no "Publish to web" — `.pbix` + screenshots only; Tableau Public as the free fallback), local Ollama, free GitHub + Actions. The `openai_compatible` LLM option may only point at a free tier and is never the default. No step may need a credit card. "SMS cost" is a modelling assumption in the profit maths; no message is ever sent.

- Repo root = `D:\Data Analysis Projects\Coupon targeting with uplift modeling`. Package `src/nudge/`, dbt project `nudge_dbt/`, DuckDB `data/warehouse.duckdb`.
- Python **3.11** pinned via `uv` (`.python-version` = `3.11`). Run everything with `uv run ...` from the repo root.
- **Real data only.** No synthetic customers/campaigns anywhere in results. Small hand-built frames are allowed only inside `tests/`.
- **SQL-first:** every customer feature is computed in dbt. Python never aggregates `purchases`.
- Never load all of `purchases` into pandas. DuckDB settings: `memory_limit: 8GB`, `threads: 6`.
- **Never use `uplift_test`** for evaluation. Splits come from `experiment_units.split` (60/20/20, stratified by `treatment_flg × target`, hash of `client_id` + seed).
- **Choose on valid, report on test:** model choice, hyperparameters, recommended share are selected on `valid`; `test` is scored once for reporting.
- **Beats random** (revised, user approved) = test bootstrap (1,000) 95% CI of Qini AUC excludes 0 **and** not significantly worse than the S-learner (paired-bootstrap diff CI upper bound ≥ 0). Models are tuned/chosen by 3-fold CV on train+valid; test scored once.
- `purchase_sum` repeats per line within a transaction: aggregate with `max`/`any_value`, never `sum`.
- Money labelled "₽ (original)"; SMS cost and margin labelled "assumption". Never convert to rupees.
- Score columns: `uplift_s`, `uplift_t`, `uplift_ct`, `uplift_x`, `uplift_forest`; plus `p_response`, `p_control`.
- Colors: treatment teal · control grey · persuadables green · sleeping dogs red.
- SQL style: lowercase keywords, one CTE per step, sqlfluff-clean; prefixes `stg_`, `int_`, marts unprefixed.
- No X5 rows committed to git. `.gitignore`: `data/`, `*.duckdb`, `*.duckdb.wal`, `.venv/`, `models/`, `dashboard/data/`, `nudge_dbt/target/`, `nudge_dbt/logs/`, `nudge_dbt/dbt_packages/`, `node_modules/`, `.next/`.
- **Stop-and-ask points** (report numbers, wait for the user): installing software (make, Node 26); SRM fails or ≥3 features with |SMD| > 0.1; ATE 95% CI includes 0; no model beats random; data contradicts the docs in a way that changes what gets built; `.pbix` assembly; creating a GitHub remote / pushing. Otherwise continue task to task.
- End each stage: tests green, MEMORY.md Status/Log/Results updated with real numbers, git commit.

## Review Focus

1. **Double-counted basket value** — a naive `sum(purchase_sum)` over product lines inflates spend ~N-lines×. Expected: transaction-level spend equals the per-transaction `max`. Pinned in Task 5 (singular test `assert_purchase_sum_constant_per_txn` + `int_transactions` grain test).
2. **Train clients with no pre-campaign purchases** — an inner join would silently drop them and bias the experiment. Expected: `experiment_units` has exactly 200,039 rows; count features are 0, recency is NULL with `has_purchases = false`. Pinned in Task 6.
3. **Garbage ages** (negative, >100, 1900-style) — expected: `age_clean` NULL and `age_band = 'unknown'`, never a crash or a fake band. Pinned in Task 3 (accepted_values on `age_band`).
4. **Tied scores** (class transformation and forests produce many ties; a constant score is possible) — expected: `decile_table` still returns 10 near-equal deciles by rank, no error. Pinned in Task 10.
5. **Selecting on test** — expected: recommended share comes from the valid curve even when the test curve's argmax differs. Pinned in Task 13 (`test_recommend_uses_valid_curve`).

---

# Part A — Core project (Stages 0–5)

### Task 1: Repo scaffold, environment, config, dbt project (Stage 0)

**Files:**
- Create: `.gitignore`, `.python-version`, `pyproject.toml`, `Makefile`, `.sqlfluff`, `configs/config.yaml`, `src/nudge/__init__.py`, `src/nudge/config.py`, `src/nudge/db.py`, `nudge_dbt/dbt_project.yml`, `nudge_dbt/profiles.yml`, `nudge_dbt/macros/safe_divide.sql`, `tests/conftest.py`, `tests/test_config.py`

**Interfaces:**
- Produces:
  - `load_config(path: str | Path = "configs/config.yaml") -> dict`
  - `connect(read_only: bool = False) -> duckdb.DuckDBPyConnection` (path from config; applies `memory_limit`, `threads`)
  - `save_table(df: pd.DataFrame, name: str, schema: str = "analysis") -> None` (create-or-replace `schema.name`)
  - `read_table(name: str, schema: str = "analysis") -> pd.DataFrame`
  - dbt vars in `dbt_project.yml`: `split_seed: 42`, `as_of_date: '2099-01-01'` (placeholder; set in Task 2)
  - pytest marker `data` = needs the real warehouse; `pytest -m "not data"` runs without it.

- [ ] **Step 1:** `git init`; write `.gitignore` (Global Constraints list) and `.python-version` (`3.11`).
- [ ] **Step 2:** `pyproject.toml` (src layout, package `nudge`). Deps: `duckdb`, `dbt-core>=1.9`, `dbt-duckdb`, `pandas`, `pyarrow`, `numpy`, `scipy`, `statsmodels`, `scikit-learn`, `lightgbm`, `scikit-uplift`, `causalml`, `shap`, `joblib`, `pyyaml`, `requests`, `matplotlib`, `jupyter`. Dev group: `pytest`, `ruff`, `sqlfluff`, `sqlfluff-templater-dbt`. Optional group `agent` (empty now; filled in Task 18).
- [ ] **Step 3:** Run `uv sync`. Expected: success. **If `causalml` fails to build:** remove it, add `econml`, record "CausalML fallback" in MEMORY.md Decisions, and Task 11 uses the fallback column of its table.
- [ ] **Step 4:** `configs/config.yaml`:

```yaml
paths: {raw_dir: data/raw, warehouse: data/warehouse.duckdb, models_dir: models, exports_dir: dashboard/data}
source:
  base_url: https://huggingface.co/datasets/pytorch-lifestream/retailhero-uplift/resolve/main/data
  files: {clients: 7634884, products: 1054470, purchases: 608830890, uplift_train: 1182429, uplift_test: 1074829}  # name: bytes of <name>.csv.gz
duckdb: {memory_limit: 8GB, threads: 6}
experiment:
  alpha: 0.05
  bootstrap_n: 1000
  smd_threshold: 0.1
  balance_features: [age_clean, card_tenure_days, has_redeemed, days_since_last_txn, txn_count, txn_count_last_30d, total_spend, avg_basket, spend_trend, regular_points_spent, express_points_spent_share, n_unique_products, n_unique_stores, own_brand_share, weekend_share]
  cuped_covariates: [txn_count_last_30d, txn_count, avg_basket]
segments: [age_band, gender, recency_bucket, frequency_bucket, tenure_bucket, has_redeemed, uses_express_points]
models: {seed: 42, lgbm: {n_estimators: 300, learning_rate: 0.05, num_leaves: 31, min_child_samples: 200}}
quadrants: {persuadable_quantile: 0.70, sleeping_dog_quantile: 0.10, response_quantile: 0.50}
policy:
  population: 100000            # profit reported per 100k customers
  margin_default: 0.20
  margin_grid: [0.15, 0.20, 0.25, 0.30]
  sms_cost: {low: null, mid: null, high: null}   # filled in Task 14 (₽ original, assumption)
  shares: 21                    # 0%, 5%, ..., 100%
```

- [ ] **Step 5: Write failing test** `tests/test_config.py`:

```python
def test_config_has_split_free_keys():
    cfg = load_config()
    assert cfg["experiment"]["bootstrap_n"] == 1000
    assert cfg["policy"]["margin_grid"] == [0.15, 0.20, 0.25, 0.30]

def test_save_and_read_table_roundtrip(tmp_warehouse):  # fixture points config warehouse at tmp_path
    save_table(pd.DataFrame({"a": [1, 2]}), "t_roundtrip")
    assert read_table("t_roundtrip")["a"].tolist() == [1, 2]
```
`tmp_warehouse` fixture in `tests/conftest.py` monkeypatches the warehouse path to a temp file.

- [ ] **Step 6:** Run `uv run pytest tests/test_config.py -v` → FAIL (import error). Implement `config.py` and `db.py`. Re-run → PASS.
- [ ] **Step 7:** dbt project by hand (not interactive `dbt init`): `dbt_project.yml` (name `nudge_dbt`, profile `nudge`, staging/intermediate as views, marts as tables, vars above). `profiles.yml`: type duckdb, `path: data/warehouse.duckdb`, `threads: 6`, settings `memory_limit: 8GB`. dbt is always run from repo root with `--project-dir nudge_dbt --profiles-dir nudge_dbt`. Macro `safe_divide(num, den)` → `case when den = 0 or den is null then null else num / den end`.
- [ ] **Step 8:** `Makefile` targets, each a thin wrapper over a command runnable by hand (`DBT = uv run dbt --no-use-colors` with the two dir flags):
  `setup` (uv sync) · `data` (`uv run python -m nudge.load`) · `build` (`$(DBT) build`) · `analyze` (`uv run python -m nudge.pipeline all`) · `export` (`uv run python -m nudge.export`) · `test` (`uv run pytest -m "not data"` + `$(DBT) test`) · `lint` (`uv run ruff check src tests` + `uv run sqlfluff lint nudge_dbt/models`) · `ask` / `sqleval` (Task 22 / 21).
  `.sqlfluff`: dialect duckdb, templater dbt, lowercase keywords.
- [ ] **Step 9: Stop-and-ask:** offer `winget install ezwinports.make`. Whether or not installed, every target must work by hand.
- [ ] **Step 10:** Run `uv run dbt debug --project-dir nudge_dbt --profiles-dir nudge_dbt` → "All checks passed!". Run `uv run ruff check src tests` → clean.
- [ ] **Step 11: Commit** `chore: scaffold repo, uv env, config, dbt project`.

---

### Task 2: Download and raw load (Stage 1)

**Files:**
- Create: `src/nudge/load.py`, `tests/test_load.py`
- Modify: `nudge_dbt/dbt_project.yml` (set `as_of_date`), `MEMORY.md`, `DATA.md`, `TASKS.md`

**Interfaces:**
- Consumes: `load_config`, `connect`
- Produces:
  - `download_file(url: str, dest: Path, expected_size: int) -> Path` — skip if `dest` exists with exact size; stream to `dest.with_suffix('.part')` then rename; raise `ValueError` on size mismatch.
  - `load_raw(con, raw_dir: Path, names: list[str]) -> dict[str, int]` — `create or replace table raw.<name> as select * from read_csv('<raw_dir>/<name>.csv.gz', header=true)`; returns row counts.
  - `main()` (module entry `python -m nudge.load`): download all, load all, print counts, max `transaction_datetime`, products columns.
  - DuckDB tables `raw.clients`, `raw.products`, `raw.purchases`, `raw.uplift_train`, `raw.uplift_test`.

- [ ] **Step 1: Failing tests** `tests/test_load.py`:

```python
def test_download_skips_when_present_with_right_size(tmp_path, monkeypatch):
    f = tmp_path / "x.csv.gz"; f.write_bytes(b"12345")
    monkeypatch.setattr("nudge.load.requests.get", lambda *a, **k: pytest.fail("network called"))
    assert download_file("http://unused", f, expected_size=5) == f

def test_download_rejects_wrong_size(tmp_path, monkeypatch):
    # fake requests.get streaming 3 bytes when 5 are expected
    ...  # stub returns iter_content -> [b"abc"]
    with pytest.raises(ValueError):
        download_file("http://x", tmp_path / "y.csv.gz", expected_size=5)
    assert not (tmp_path / "y.csv.gz").exists()

@pytest.mark.data
def test_raw_row_counts():
    con = connect(read_only=True)
    counts = {t: con.sql(f"select count(*) from raw.{t}").fetchone()[0] for t in ["clients", "uplift_train", "purchases"]}
    assert counts == {"clients": 400162, "uplift_train": 200039, "purchases": 45786568}
```

- [ ] **Step 2:** `uv run pytest tests/test_load.py -m "not data" -v` → FAIL. Implement. → PASS.
- [ ] **Step 3:** Run `uv run python -m nudge.load` (background; ~610 MB download). Then `uv run pytest tests/test_load.py -v` → all PASS. **If row counts differ from the expected values → stop-and-ask.**
- [ ] **Step 4:** Record in MEMORY.md "Key facts": products columns (exact names), max `transaction_datetime`, min `transaction_datetime`, raw column types of `purchases`. Set dbt var `as_of_date` = date of max `transaction_datetime` + 1 day. Fix DATA.md/TASKS.md mirror name → `pytorch-lifestream/retailhero-uplift`.
- [ ] **Step 5: Commit** `feat: download X5 data and load raw schema`.

---

### Task 3: dbt staging models + tests (Stage 1)

**Files:**
- Create: `nudge_dbt/models/staging/_staging.yml`, `stg_clients.sql`, `stg_purchases.sql`, `stg_products.sql`, `stg_uplift_train.sql`, `nudge_dbt/tests/assert_no_purchases_after_as_of.sql`

**Interfaces:**
- Consumes: sources `raw.*` (declared in `_staging.yml`)
- Produces (columns later models rely on):
  - `stg_clients`: `client_id, first_issue_date (date), first_redeem_date (date, null = never), has_redeemed (bool), age_raw, age_clean (int, null if invalid), age_band (text), gender`
  - `stg_purchases`: all raw columns typed; `transaction_datetime` timestamp; `txn_date` date
  - `stg_products`: `product_id` + typed product columns as found in Task 2 (incl. own-brand flag and alcohol flag as booleans, and the category level columns)
  - `stg_uplift_train`: `client_id, treatment_flg (int), target (int)`

- [ ] **Step 1:** Write `_staging.yml` with sources and tests: `unique` + `not_null` on `client_id` (clients, uplift_train) and `product_id` (products); `accepted_values` `treatment_flg`, `target` ∈ [0, 1]; `relationships` `stg_uplift_train.client_id` → `stg_clients.client_id`; `accepted_values` `age_band` ∈ `['<25','25-34','35-44','45-54','55-64','65+','unknown']`; `accepted_values` `gender` ∈ `['U','F','M']`.
- [ ] **Step 2:** Singular test `assert_no_purchases_after_as_of.sql`: returns rows from `stg_purchases` where `transaction_datetime >= '{{ var("as_of_date") }}'`.
- [ ] **Step 3:** Run `uv run dbt build --select staging ...` → FAIL (models missing). Write the four models. Age rule: `age_clean = age` when `14 <= age <= 100` else NULL; `age_band` from `age_clean`, `'unknown'` when NULL (record the rule and the share of invalid ages in MEMORY.md; adjust thresholds only if EDA in Task 4 shows a reason, and record that).
- [ ] **Step 4:** Run `uv run dbt build --select staging ...` → all models and tests PASS.
- [ ] **Step 5:** Products join coverage (DATA.md check 6): `select avg((p.product_id is not null)::int) from stg_purchases s left join stg_products p using (product_id)` → record in MEMORY.md.
- [ ] **Step 6: Commit** `feat: dbt staging models with source and singular tests`.

---

### Task 4: EDA notebook (Stage 1)

**Files:**
- Create: `notebooks/01_eda.ipynb`, `src/nudge/eda.py`

**Interfaces:**
- Produces: `query(sql: str) -> pd.DataFrame` (read-only connection) in `eda.py`; notebooks call only `nudge.*` functions and SQL.

- [ ] **Step 1:** Notebook sections per DESIGN.md A1: customer base (tenure, age, redeem status, purchase-frequency distribution), raw T vs C conversion, basket size, visit frequency, category mix, loyalty point usage. Every number from SQL on DuckDB staging models.
- [ ] **Step 2:** From the distributions, choose bucket edges for `recency_bucket` (days since last txn), `frequency_bucket` (txn_count), `tenure_bucket` (card tenure days) — 4 buckets each, readable edges, roughly balanced. Record edges in MEMORY.md Decisions.
- [ ] **Step 3:** Run all cells: `uv run jupyter nbconvert --to notebook --execute --inplace notebooks/01_eda.ipynb` → no errors.
- [ ] **Step 4: Commit** `docs: EDA notebook and bucket decisions`.

---

### Task 5: Intermediate models (Stage 2)

**Files:**
- Create: `nudge_dbt/models/intermediate/_intermediate.yml`, `int_transactions.sql`, `int_client_category_spend.sql`, `int_client_time_patterns.sql`, `nudge_dbt/tests/assert_purchase_sum_constant_per_txn.sql`

**Interfaces:**
- Produces:
  - `int_transactions` (one row per `transaction_id`): `transaction_id, client_id, transaction_datetime, txn_date, store_id, purchase_sum (max over lines), regular_points_received, express_points_received, regular_points_spent, express_points_spent (each max over lines), n_lines, n_products, own_brand_spend, alcohol_spend (sum of trn_sum_from_iss over flagged lines)`
  - `int_client_category_spend` (client × category at the level chosen in Task 2/4): `client_id, category, spend`
  - `int_client_time_patterns` (one row per client): `client_id, weekend_share, evening_share (hour >= 18), avg_days_between_txns`

- [ ] **Step 1:** `_intermediate.yml`: `unique` + `not_null` on `int_transactions.transaction_id`; `unique` on `int_client_time_patterns.client_id`.
- [ ] **Step 2:** Singular test `assert_purchase_sum_constant_per_txn.sql`: from `stg_purchases`, group by `transaction_id` having `min(purchase_sum) <> max(purchase_sum)`. **If it returns rows → stop-and-ask** (the "aggregate with max" assumption is wrong; record counts).
  Points columns: verify the same constancy with a quick query; if points vary per line, use `sum` for them and record that in MEMORY.md.
- [ ] **Step 3:** Run `uv run dbt build --select intermediate ...` → FAIL. Write the models. → PASS.
- [ ] **Step 4: Commit** `feat: intermediate transaction, category and time models`.

---

### Task 6: Marts with split + singular tests (Stage 2)

**Files:**
- Create: `nudge_dbt/models/marts/_marts.yml`, `customer_features.sql`, `experiment_units.sql`, `nudge_dbt/tests/assert_experiment_units_complete.sql`

**Interfaces:**
- Produces:
  - `customer_features` (one row per client in `stg_clients`): `client_id, age_clean, age_band, gender, card_tenure_days, has_redeemed, days_issue_to_redeem, has_purchases, days_since_last_txn, txn_count, txn_count_last_30d, total_spend, avg_basket, spend_trend, regular_points_received, express_points_received, regular_points_spent, express_points_spent, express_points_spent_share, uses_express_points, n_unique_products, n_unique_stores, own_brand_share, alcohol_share, top_category_share, category_entropy, weekend_share, evening_share, avg_days_between_txns, recency_bucket, frequency_bucket, tenure_bucket`. All "days" are relative to `as_of_date`. Clients with no purchases: counts/spend 0, ratios and recency NULL, `has_purchases = false`, buckets `'none'`.
  - `experiment_units`: `stg_uplift_train` **left join** `customer_features` + `split` ∈ {`train`,`valid`,`test`}.
  - Every column has a description in `_marts.yml` (Task 18 reads them).

- [ ] **Step 1:** `_marts.yml` tests: `unique` + `not_null` `client_id` on both marts; `accepted_values` `split`; `accepted_values` on bucket columns (edges from Task 4 + `'none'`); `not_null` `treatment_flg`, `target`.
- [ ] **Step 2:** Singular test `assert_experiment_units_complete.sql`: returns a row when `(select count(*) from experiment_units) <> (select count(*) from stg_uplift_train)`.
- [ ] **Step 3:** Run `uv run dbt build --select marts ...` → FAIL. Write `customer_features.sql` (spend_trend = spend last 30d / spend prior 30d via `safe_divide`; `category_entropy` = −Σ p·ln p over category spend shares). Write `experiment_units.sql`; split algorithm:

```sql
ranked as (
    select *,
        row_number() over (partition by treatment_flg, target
                           order by hash(client_id || '{{ var("split_seed") }}')) as rn,
        count(*) over (partition by treatment_flg, target) as n
    from joined
)
select *, case when rn <= 0.6 * n then 'train' when rn <= 0.8 * n then 'valid' else 'test' end as split
from ranked
```
(The split seed lives in dbt vars, not config.yaml, so it stays in SQL.)
- [ ] **Step 4:** Run `uv run dbt build ...` (full) → all PASS. Check split shares: `select split, count(*), avg(target), avg(treatment_flg) from experiment_units group by 1` ≈ 0.6/0.2/0.2 with equal rates. Record in MEMORY.md.
- [ ] **Step 5:** `uv run sqlfluff lint nudge_dbt/models` → clean (fix or `sqlfluff fix`).
- [ ] **Step 6: Commit** `feat: customer_features and experiment_units marts with split`.

---

### Task 7: Experiment statistics (Stage 2)

**Files:**
- Create: `src/nudge/experiment.py`, `tests/test_experiment.py`

**Interfaces:**
- Produces (all dataclasses frozen):
  - `SRMResult(chi2: float, p_value: float, share_treatment: float)`; `srm_test(n_treatment: int, n_control: int, expected_share: float = 0.5) -> SRMResult`
  - `smd_table(df: pd.DataFrame, features: list[str], treatment_col: str = "treatment_flg", threshold: float = 0.1) -> pd.DataFrame` → columns `feature, mean_t, mean_c, smd, flagged` (pooled-SD SMD; NaNs dropped per feature)
  - `EffectEstimate(ate: float, ci_low: float, ci_high: float, se: float, p_value: float, conv_t: float, conv_c: float, method: str)`
  - `ate_diff_in_props(y: np.ndarray, t: np.ndarray, alpha: float = 0.05) -> EffectEstimate` (unpooled SE, normal CI)
  - `ate_bootstrap(y, t, n_boot: int = 1000, seed: int = 0, alpha: float = 0.05) -> EffectEstimate` (percentile CI, resample within arms)
  - `CupedResult(estimate: EffectEstimate, theta: np.ndarray, variance_reduction: float)`; `cuped(y, t, x: np.ndarray) -> CupedResult` — θ from pooled OLS of y on centered x (k covariates); `y_adj = y − (x − x̄)·θ`; diff-in-means on `y_adj`; `variance_reduction = 1 − var(y_adj)/var(y)`. NaNs in x filled with column means before fitting.
  - `regression_adjusted_ate(y, t, x) -> EffectEstimate` — statsmodels OLS `y ~ t + x_centered`, HC2 SE.
  - `per_1000(e: EffectEstimate) -> float` = `ate * 1000`.

- [ ] **Step 1: Failing tests:**

```python
def test_srm_balanced():       assert srm_test(100_000, 100_000).p_value > 0.99
def test_srm_unbalanced():     assert srm_test(101_000, 99_000).p_value < 1e-4

def test_ate_exact():
    y = np.r_[np.ones(60), np.zeros(40), np.ones(50), np.zeros(50)]
    t = np.r_[np.ones(100), np.zeros(100)]
    e = ate_diff_in_props(y, t)
    assert e.ate == pytest.approx(0.10) and e.ci_low < 0.10 < e.ci_high

def test_bootstrap_ci_close_to_normal():
    rng = np.random.default_rng(1); t = rng.integers(0, 2, 20_000)
    y = rng.binomial(1, 0.5 + 0.03 * t)
    a, b = ate_diff_in_props(y, t), ate_bootstrap(y, t, n_boot=1000, seed=0)
    assert abs(a.ci_low - b.ci_low) < 0.005 and abs(a.ci_high - b.ci_high) < 0.005

def test_cuped_reduces_variance_and_keeps_ate():
    rng = np.random.default_rng(2); n = 50_000; x = rng.normal(size=(n, 1)); t = rng.integers(0, 2, n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(x[:, 0] + 0.2 * t)))).astype(float)
    r, plain = cuped(y, t, x), ate_diff_in_props(y, t)
    assert r.variance_reduction > 0.05
    assert (r.estimate.ci_high - r.estimate.ci_low) < (plain.ci_high - plain.ci_low)
    assert r.estimate.ate == pytest.approx(regression_adjusted_ate(y, t, x).ate, abs=0.003)

def test_cuped_never_increases_variance_with_useless_covariate():
    rng = np.random.default_rng(3); n = 20_000; t = rng.integers(0, 2, n); y = rng.binomial(1, 0.5, n).astype(float)
    assert cuped(y, t, rng.normal(size=(n, 1))).variance_reduction >= -1e-3

def test_smd_flags_imbalanced_feature():
    df = pd.DataFrame({"treatment_flg": [1]*100 + [0]*100, "a": [1.0]*100 + [0.0]*100, "b": list(range(100))*2})
    out = smd_table(df, ["a", "b"]).set_index("feature")
    assert out.loc["a", "flagged"] and not out.loc["b", "flagged"]
```

- [ ] **Step 2:** `uv run pytest tests/test_experiment.py -v` → FAIL. Implement. → PASS.
- [ ] **Step 3: Commit** `feat: SRM, balance, ATE, bootstrap and CUPED`.

---

### Task 8: Experiment readout step + notebook + checkpoint (Stage 2)

**Files:**
- Create: `src/nudge/pipeline.py`, `notebooks/02_experiment_readout.ipynb`, `tests/test_pipeline_data.py`

**Interfaces:**
- Consumes: `experiment.*`, `connect`, `save_table`, config `experiment.*`
- Produces:
  - CLI `python -m nudge.pipeline {readout|segments|models|policy|power|all}`; `all` runs them in that order.
  - `run_readout() -> None` writes `analysis.experiment_summary` (one row: `n_t, n_c, srm_chi2, srm_p, conv_t, conv_c, ate, ate_ci_low, ate_ci_high, ate_p, boot_ci_low, boot_ci_high, cuped_ate, cuped_ci_low, cuped_ci_high, variance_reduction, reg_ate, reg_ci_low, reg_ci_high, rel_lift, extra_buyers_per_1000, avg_basket_value`) and `analysis.balance` (smd_table output).
  - `avg_basket_value` = `avg(purchase_sum)` from `int_transactions` for clients in `experiment_units` (₽ original). Readout uses **all** 200,039 units (randomization is over the whole set).

- [ ] **Step 1:** `tests/test_pipeline_data.py` (marked `data`): after `run_readout()`, `experiment_summary` has 1 row, `n_t + n_c == 200039`, `ate_ci_low <= ate <= ate_ci_high`, `variance_reduction >= 0`; `balance` has one row per `balance_features` entry.
- [ ] **Step 2:** Run → FAIL. Implement `run_readout`. `uv run python -m nudge.pipeline readout` then rerun test → PASS.
- [ ] **Step 3:** Notebook 02 presents both tables, a T vs C conversion chart with CI bars and an SMD dot plot (teal/grey). Execute via nbconvert → no errors.
- [ ] **Step 4: Checkpoint.** Record SRM p, ATE (pp, CI), CUPED variance reduction, relative lift, extra buyers per 1,000 in MEMORY.md Results. **Stop-and-ask if** `srm_p < 0.01`, ≥3 flagged SMD features, or the ATE CI includes 0.
- [ ] **Step 5: Commit** `feat: experiment readout with CUPED (checkpoint)`.

---

### Task 9: Segment lift (Stage 3)

**Files:**
- Create: `src/nudge/segments.py`, `tests/test_segments.py`
- Modify: `src/nudge/pipeline.py` (`run_segments`)

**Interfaces:**
- Produces:
  - `segment_lift(df, segment_col: str, y: str = "target", t: str = "treatment_flg", alpha: float = 0.05) -> pd.DataFrame` → `segment_var, segment, n_t, n_c, conv_t, conv_c, lift, ci_low, ci_high, p_value` (uses `ate_diff_in_props` per level).
  - `all_segment_lifts(df, cols: list[str]) -> pd.DataFrame` → concat + `p_adj` (Benjamini–Hochberg, statsmodels `multipletests(method="fdr_bh")`) + `significant` (`p_adj < 0.05`).
  - `run_segments()` writes `analysis.segments` over all experiment units, cols from config `segments`.

- [ ] **Step 1: Failing tests:** a frame with two levels where level A has lift 0.2 and B has 0 (n=2,000 each) → A `significant`, B not; `p_adj >= p_value` for every row; a level with zero control rows yields NaN lift, not an exception.
- [ ] **Step 2:** FAIL → implement → PASS. Run `uv run python -m nudge.pipeline segments`.
- [ ] **Step 3: Commit** `feat: segment lift with BH correction`.

---

### Task 10: Uplift evaluation metrics (Stage 3)

**Files:**
- Create: `src/nudge/evaluate.py`, `tests/test_evaluate.py`

**Interfaces:**
- Produces:
  - `qini_auc(y, t, score) -> float` (sklift `qini_auc_score`)
  - `uplift_at_k(y, t, score, k: float = 0.3) -> float` (sklift `uplift_at_k`, `strategy="overall"`)
  - `decile_table(y, t, score, n_bins: int = 10) -> pd.DataFrame` → `decile (1 = highest score), n, n_t, n_c, conv_t, conv_c, uplift, mean_pred`. Bins by **rank** (`rank(method="first")` on score descending), so ties and constant scores still give equal-size bins. Empty arm → NaN, not error.
  - `bootstrap_qini_ci(y, t, score, n_boot: int = 1000, seed: int = 0) -> tuple[float, float]` (95% percentile)
  - `beats_random(ci: tuple[float, float], qini: float, s_learner_qini: float) -> bool` = `ci[0] > 0 and qini > s_learner_qini`
  - `qini_curve_points(y, t, score, n_points: int = 101) -> pd.DataFrame` → `share, qini` (for the dashboard)

- [ ] **Step 1: Failing tests:**

```python
def _sim(n=20_000, seed=0):
    rng = np.random.default_rng(seed); x = rng.normal(size=n); t = rng.integers(0, 2, n)
    y = rng.binomial(1, 0.4 + 0.2 * t * (x > 0)); return x, t, y

def test_perfect_ranking_beats_random():
    x, t, y = _sim(); rnd = np.random.default_rng(9).random(len(x))
    assert qini_auc(y, t, x) > qini_auc(y, t, rnd) and abs(qini_auc(y, t, rnd)) < 0.05

def test_decile_table_handles_constant_score():
    x, t, y = _sim(); d = decile_table(y, t, np.zeros(len(x)))
    assert list(d.decile) == list(range(1, 11)) and d.n.max() - d.n.min() <= 1

def test_deciles_fall_for_good_score():
    x, t, y = _sim(); d = decile_table(y, t, x)
    assert d.uplift.iloc[:5].mean() > d.uplift.iloc[5:].mean()

def test_beats_random_rule():
    assert beats_random((0.01, 0.05), 0.03, 0.02)
    assert not beats_random((-0.01, 0.05), 0.03, 0.02)
    assert not beats_random((0.01, 0.05), 0.02, 0.03)
```

- [ ] **Step 2:** FAIL → implement → PASS.
- [ ] **Step 3: Commit** `feat: Qini, uplift@k, deciles, bootstrap CI`.

---

### Task 11: Uplift models (Stage 3)

**Files:**
- Create: `src/nudge/uplift_models.py`, `tests/test_uplift_models.py`

**Interfaces:**
- Produces:
  - `feature_columns(df: pd.DataFrame) -> list[str]` — all `experiment_units` columns except `client_id, treatment_flg, target, split`; categorical text columns (`age_band, gender, *_bucket`) cast to pandas `category`.
  - Protocol `UpliftModel`: `fit(X: pd.DataFrame, t: np.ndarray, y: np.ndarray) -> UpliftModel`; `predict_uplift(X) -> np.ndarray`.
  - `build_models(lgbm_params: dict, seed: int) -> dict[str, UpliftModel]` with keys `s, t, ct, x, forest` (score columns `uplift_<key>`).

    | key | primary | fallback (no CausalML) |
    |---|---|---|
    | s | sklift `SoloModel(LGBMClassifier)` | same |
    | t | sklift `TwoModels(..., method="vanilla")` | same |
    | ct | sklift `ClassTransformation(LGBMClassifier)` | same |
    | x | CausalML `BaseXClassifier(LGBMClassifier, LGBMRegressor)` | hand-written X-learner on LightGBM, propensity 0.5 |
    | forest | CausalML `UpliftRandomForestClassifier(control_name="0")` on numeric features (NaN → -1) | EconML `CausalForestDML` (discrete treatment) |

  - `fit_response_models(X, t, y, lgbm_params, seed) -> tuple[LGBMClassifier, LGBMClassifier]` = (`response`: trained on treated rows → `p_response`; `control`: trained on control rows → `p_control`).
  - `save_model(obj, name: str) -> Path` / `load_model(name: str)` via joblib under `paths.models_dir`.

- [ ] **Step 1: Failing test** (synthetic frame is test-only):

```python
@pytest.mark.parametrize("key", ["s", "t", "ct", "x", "forest"])
def test_model_finds_heterogeneous_effect(key):
    rng = np.random.default_rng(0); n = 8_000
    X = pd.DataFrame({"x0": rng.normal(size=n), "x1": rng.normal(size=n)}); t = rng.integers(0, 2, n)
    y = rng.binomial(1, 0.3 + 0.3 * t * (X.x0 > 0))
    m = build_models({"n_estimators": 100, "learning_rate": 0.1, "num_leaves": 15, "min_child_samples": 50}, seed=0)[key]
    u = m.fit(X, t, y).predict_uplift(X)
    assert u.shape == (n,) and u[X.x0 > 0].mean() > u[X.x0 <= 0].mean() + 0.1
```

- [ ] **Step 2:** FAIL → implement → PASS (the forest test may take a minute; keep n as written).
- [ ] **Step 3: Commit** `feat: five uplift models and response models`.

---

### Task 12: Train, select on valid, score test + checkpoint (Stage 3)

**Files:**
- Modify: `src/nudge/pipeline.py` (`run_models`), `tests/test_pipeline_data.py`

**Interfaces:**
- Consumes: `uplift_models.*`, `evaluate.*`
- Produces:
  - `analysis.scores`: one row per experiment unit (all splits): `client_id, split, treatment_flg, target, uplift_s, uplift_t, uplift_ct, uplift_x, uplift_forest, p_response, p_control`
  - `analysis.model_comparison`: `model, split ∈ {valid,test}, qini_auc, qini_ci_low, qini_ci_high, uplift_at_30, beats_random (test rows only), is_best`
  - `analysis.deciles`: `model, split, decile, n, n_t, n_c, conv_t, conv_c, uplift, mean_pred`
  - `analysis.qini_curves`: `model, split, share, qini` (+ a `random` model row set)
  - `analysis.run_meta` key/value: `best_model`, `best_model_beats_random`, `uplift_library` (causalml/fallback)

- [ ] **Step 1:** Data test: `scores` has 200,039 rows and no NULL `uplift_*`; `model_comparison` has exactly one `is_best` and it was chosen by **valid** Qini AUC (assert the best row's valid `qini_auc` is the max over valid rows).
- [ ] **Step 2:** Implement `run_models`: fit on `train`; light tuning = try `num_leaves ∈ {15, 31, 63}` × `min_child_samples ∈ {100, 200, 400}` per model on valid Qini AUC (forest: `max_depth ∈ {4, 6, 8}`), keep best params, refit on train, score all rows once, compute metrics on valid and test, save models. Run `uv run python -m nudge.pipeline models` (background) → test PASS.
- [ ] **Step 3: Checkpoint.** Record best model, its test Qini AUC with CI, uplift@30% vs random (= overall ATE) in MEMORY.md Results. **If `best_model_beats_random` is false → stop-and-ask** (spec fallback: policy from segment rules; dashboard/memo carry the caveat).
- [ ] **Step 4: Commit** `feat: train, select on valid, evaluate on test (checkpoint)`.

---

### Task 13: Policy maths + quadrants (Stage 4)

**Files:**
- Create: `src/nudge/policy.py`, `tests/test_policy.py`

**Interfaces:**
- Produces:
  - `profit_curve(y, t, score, avg_basket: float, margin: float, sms_cost: float, population: int, n_shares: int = 21) -> pd.DataFrame` → `share, n_targeted, uplift_in_top, incr_purchasers, revenue, cost, profit`. For share k>0: top-k by score; `uplift_in_top = conv_t − conv_c` observed in that slice; `incr_purchasers = uplift_in_top · k · population`; `revenue = incr · avg_basket · margin`; `cost = k · population · sms_cost`. Share 0 → all zeros.
  - `strategy_curves(y, t, scores: dict[str, np.ndarray], **econ) -> pd.DataFrame` — long format with `strategy ∈ {uplift, response, random}` (`random` uses the overall ATE for every k, i.e. analytic, no RNG) plus the `send_all` point = random at k=1.
  - `best_share(curve: pd.DataFrame, max_messages: int | None = None) -> tuple[float, float]` → (share, profit) argmax over rows with `n_targeted <= max_messages`.
  - `recommend(valid_curve, test_curve, max_messages=None) -> dict` → `{"share": <from valid>, "profit_test": <test profit at that share>, "profit_send_all_test": <test profit at k=1>}`.
  - `sensitivity_grid(y, t, score, avg_basket, margins: list[float], sms_costs: dict[str, float], population) -> pd.DataFrame` → `margin, sms_cost_level, sms_cost, best_share, best_profit, profit_send_all`.
  - `assign_quadrant(uplift: np.ndarray, p_control: np.ndarray, persuadable_cut: float, sleeping_dog_cut: float, response_cut: float) -> np.ndarray[str]`: `uplift >= persuadable_cut` → `persuadable`; `uplift <= sleeping_dog_cut and uplift < 0` → `sleeping_dog`; else `p_control >= response_cut` → `sure_thing`; else `lost_cause`. Cuts are quantiles from config, computed on **valid**.

- [ ] **Step 1: Failing tests:**

```python
def test_profit_zero_at_zero_share(sim):   assert profit_curve(*sim, 100, 0.2, 1.0, 100_000).iloc[0].profit == 0
def test_budget_respected(sim):
    c = profit_curve(*sim, 100, 0.2, 1.0, 100_000); s, _ = best_share(c, max_messages=30_000)
    assert s * 100_000 <= 30_000
def test_free_sms_positive_uplift_targets_everyone():
    rng = np.random.default_rng(0); n = 20_000; t = rng.integers(0, 2, n); score = rng.random(n)
    y = t.copy()                                              # uplift exactly 1 in every slice
    assert best_share(profit_curve(y, t, score, 100, 0.2, 0.0, 100_000))[0] == 1.0
def test_recommend_uses_valid_curve():
    valid = pd.DataFrame({"share": [0, .3, 1], "n_targeted": [0, 3, 10], "profit": [0, 5, 1]})
    test  = pd.DataFrame({"share": [0, .3, 1], "n_targeted": [0, 3, 10], "profit": [0, 2, 9]})
    r = recommend(valid, test); assert r["share"] == .3 and r["profit_test"] == 2 and r["profit_send_all_test"] == 9
def test_quadrants():
    q = assign_quadrant(np.array([.2, -.2, 0, 0]), np.array([.5, .5, .9, .1]), .1, -.1, .5)
    assert list(q) == ["persuadable", "sleeping_dog", "sure_thing", "lost_cause"]
```
`sim` fixture: `(y, t, score)` from Task 10's `_sim`.

- [ ] **Step 2:** FAIL → implement → PASS.
- [ ] **Step 3: Commit** `feat: profit curves, budget optimizer, quadrants`.

---

### Task 14: Policy step, cost defaults, quadrant profiles, SHAP (Stage 4)

**Files:**
- Modify: `src/nudge/pipeline.py` (`run_policy`), `configs/config.yaml` (`sms_cost`), `MEMORY.md`, `tests/test_pipeline_data.py`
- Create: `src/nudge/explain.py`

**Interfaces:**
- Consumes: `policy.*`, `analysis.scores`, `analysis.experiment_summary`, `run_meta.best_model`
- Produces:
  - SMS cost defaults (₽ original, assumption): `breakeven = ate × avg_basket_value × margin_default`; `mid = breakeven` (sending to everyone just breaks even), `low = 0.5 × breakeven`, `high = 2 × breakeven`, rounded to 2 dp, written to `config.yaml` once and recorded in MEMORY.md Decisions with this reasoning.
  - `analysis.profit_curve` (`split, strategy, share, n_targeted, incr_purchasers, revenue, cost, profit, margin, sms_cost_level`) for the default margin × all 3 cost levels, valid and test.
  - `analysis.policy_recommendation` (one row per cost level: `sms_cost_level, share, profit_test, profit_send_all_test, profit_ratio`).
  - `analysis.sensitivity` (test).
  - `analysis.scores` gains `decile` (best model, rank on its own split), `quadrant`, `selected_by_policy` (top recommended share at mid cost, within split).
  - `analysis.quadrant_profiles`: per quadrant `n, share, conv_t, conv_c, observed_uplift` (test) + mean of `age_clean, txn_count, avg_basket, days_since_last_txn, express_points_spent_share, has_redeemed`.
  - `explain.surrogate_shap(X: pd.DataFrame, uplift: np.ndarray, seed: int) -> tuple[pd.DataFrame, float]` — fit LGBMRegressor on train-split X → best model's uplift; return (`feature, mean_abs_shap, mean_shap_sign`) sorted desc, and surrogate R² on valid. Written to `analysis.shap_importance` + `run_meta.surrogate_r2`.
  - If `best_model_beats_random` is false (and the user agreed to continue): `score` for the uplift strategy = segment-rule score (observed segment lift from `analysis.segments` for the single most significant segment variable, mapped onto each client); record which in `run_meta.policy_basis`.

- [ ] **Step 1:** Data tests: `policy_recommendation` has 3 rows; at `high` cost, recommended share ≤ share at `low` cost; quadrant counts sum to 200,039; `shap_importance` non-empty.
- [ ] **Step 2:** Implement; run `uv run python -m nudge.pipeline policy` → PASS.
- [ ] **Step 3: Checkpoint** numbers → MEMORY.md Results: recommended share (mid cost), profit vs send-to-all, top 5 SHAP drivers, surrogate R².
- [ ] **Step 4: Commit** `feat: targeting policy, sensitivity, quadrants, SHAP`.

---

### Task 15: Power analysis, next-experiment plan, notebook 03 (Stage 4)

**Files:**
- Create: `src/nudge/power.py`, `tests/test_power.py`, `reports/next_experiment_plan.md`, `notebooks/03_uplift_and_policy.ipynb`
- Modify: `src/nudge/pipeline.py` (`run_power`)

**Interfaces:**
- Produces:
  - `sample_size_per_arm(p_control: float, mde_abs: float, alpha: float = 0.05, power: float = 0.8) -> int` (Cohen's h + statsmodels `NormalIndPower`, ceil)
  - `with_cuped(n: int, variance_reduction: float) -> int` = `ceil(n × (1 − variance_reduction))`
  - `mde_for_n(p_control: float, n_per_arm: int, alpha=0.05, power=0.8) -> float`
  - `run_power()` writes `analysis.power` for MDE ∈ {0.5, 1, 2, 3} pp at observed control conversion, with and without CUPED.

- [ ] **Step 1: Failing tests:** `380 <= sample_size_per_arm(0.5, 0.1) <= 395`; `with_cuped(1000, 0.3) == 700`; `mde_for_n(0.5, sample_size_per_arm(0.5, 0.02)) == pytest.approx(0.02, abs=0.001)`.
- [ ] **Step 2:** FAIL → implement → PASS. Run `uv run python -m nudge.pipeline power`.
- [ ] **Step 3:** Write `reports/next_experiment_plan.md` per DESIGN.md A8 with the 3 arms (uplift-targeted / random / control), guardrails, MDE and n from `analysis.power`, duration, no-peeking rule, analysis plan. Only real numbers.
- [ ] **Step 4:** Notebook 03: segment chart, Qini curves, decile bars, calibration, quadrants, profit curves, sensitivity heatmap, SHAP bar. Execute → no errors. Run `uv run pytest -m "not data"` and `-m data` → all PASS.
- [ ] **Step 5: Commit** `feat: power analysis, experiment plan, uplift notebook`.

---

### Task 16: Dashboard exports + build guide (Stage 5)

**Files:**
- Create: `src/nudge/export.py`, `tests/test_export.py`, `dashboard/BUILD_GUIDE.md`

**Interfaces:**
- Consumes: `analysis.*`, `customer_features`
- Produces: `export_all(out_dir: Path) -> list[Path]` writing Parquet **and** CSV for: `fact_customer_scores` (from `analysis.scores`), `dim_customer` (client_id + segment attributes), `agg_deciles`, `agg_segments`, `agg_profit_curve`, `agg_experiment_summary`, `agg_balance`, `agg_model_comparison`, `agg_qini_curves`, `agg_sensitivity`, `agg_quadrant_profiles`, `agg_shap`, `agg_power`. Module entry `python -m nudge.export`.

- [ ] **Step 1: Failing test** (`tmp_warehouse` with tiny `analysis.*` tables): `export_all` writes 13 × 2 files and each CSV row count equals its source table.
- [ ] **Step 2:** FAIL → implement → PASS. Run `uv run python -m nudge.export` on real data.
- [ ] **Step 3:** `dashboard/BUILD_GUIDE.md`: for each of DESIGN.md B pages 1–4: which tables, relationships (`client_id` fact→dim), every visual (type, fields, sort), what-if parameters (margin, SMS cost, budget) and the DAX for profit given the parameters (`agg_profit_curve`-based), the takeaway title written from real numbers, colors (hex values for teal/grey/green/red), "₽ (original)" and "assumption" labels. Also a Tableau Public note for the fallback.
- [ ] **Step 4: Stop-and-ask:** user installs Power BI Desktop, builds `dashboard/nudge.pbix` from the guide, saves 4 screenshots to `dashboard/screenshots/`. Continue with Task 17 meanwhile.
- [ ] **Step 5: Commit** `feat: dashboard exports and Power BI build guide`.

---

### Task 17: Memo, README results, docs, CI, launch (Stage 5)

**Files:**
- Create: `reports/decision_memo.md`, `reports/decision_memo.pdf`, `.github/workflows/ci.yml`, `docs/lineage.png`
- Modify: `README.md`, `MEMORY.md`, `TASKS.md`

- [ ] **Step 1:** `decision_memo.md` per DESIGN.md template, ≤1 page, every number from `analysis.*` (mid cost unless stated); state assumptions and the model-vs-random result honestly. Export PDF (pandoc if present, else the `anthropic-skills:pdf` skill).
- [ ] **Step 2:** README Results: replace the template bullets with real numbers; add caveats (SMS not a discount, ₽ 2019, assumed costs); add the lineage screenshot from `uv run dbt docs generate ...` + `dbt docs serve`.
- [ ] **Step 3:** CI `ci.yml` (ubuntu-latest, `astral-sh/setup-uv`, Python 3.11): `uv sync`, `ruff check`, `sqlfluff lint nudge_dbt/models`, `dbt parse` and `dbt compile` (empty DuckDB file is fine), `pytest -m "not data"`. No data download.
- [ ] **Step 4:** Verify locally: `uv run pytest -m "not data"` PASS, `uv run dbt compile ...` PASS, lint clean.
- [ ] **Step 5:** MEMORY.md: Status, Log, Results table, resume bullet filled with real numbers; TASKS.md boxes ticked.
- [ ] **Step 6: Commit** `docs: decision memo, results, CI`. **Stop-and-ask:** create a GitHub repo and push?

---

# Part B — Text-to-SQL add-on (Stage 6, local demo)

### Task 18: Agent deps + schema context

**Files:**
- Create: `src/nudge/sql_agent/__init__.py`, `schema_context.py`, `tests/sql_agent/test_schema_context.py`
- Modify: `pyproject.toml` (`agent` group: `langgraph`, `langchain-core`, `langchain-ollama`, `langchain-openai`, `sqlglot`, `fastapi`, `uvicorn`, `httpx`)

**Interfaces:**
- Produces:
  - `ALLOWED_TABLES: dict[str, set[str]]` built by `build_allowlist(con) -> dict[str, set[str]]` from `information_schema.columns` for `main.customer_features`, `main.experiment_units` and every `analysis.*` table except `run_meta`. Keys are qualified (`analysis.deciles`) plus unqualified mart names.
  - `SENSITIVE_COLUMNS = {"client_id"}`
  - `schema_prompt(allowlist, marts_yml: Path = Path("nudge_dbt/models/marts/_marts.yml")) -> str` — table/column list with descriptions from dbt YAML (analysis tables get short hand-written descriptions in `sql_agent/analysis_tables.yaml`).

- [ ] **Step 1:** Failing test: allowlist contains `customer_features`, excludes anything in `raw` or staging; `schema_prompt` contains the description of `avg_basket`. → FAIL → implement → PASS.
- [ ] **Step 2: Commit** `feat(agent): schema context and allowlist`.

---

### Task 19: Guardrails (each layer tested alone)

**Files:**
- Create: `src/nudge/sql_agent/guardrails.py`, `tests/sql_agent/test_guardrails.py`

**Interfaces:**
- Produces:
  - `ValidationResult(ok: bool, reason: str | None, sql: str)`
  - `validate_sql(sql: str, allowlist: dict[str, set[str]], sensitive: set[str]) -> ValidationResult` (sqlglot, dialect duckdb). Reasons: `parse_error`, `multiple_statements`, `not_select`, `forbidden_node` (any Insert/Update/Delete/Create/Drop/Alter/Command/Pragma/Copy/Attach), `forbidden_function` (`read_csv*`, `read_parquet`, `read_json*`, `glob`, `query_table`, `sniff_csv`), `table_not_allowed` (CTE names excluded), `sensitive_column` (a sensitive column appears un-aggregated in the outermost projection, including via `*`).
  - `enforce_limit(sql: str, max_rows: int = 1000) -> str` — add `LIMIT max_rows`, or lower an existing larger limit.
  - `execute_readonly(sql: str, db_path: Path, timeout_s: float = 10) -> pd.DataFrame` — `duckdb.connect(db_path, read_only=True)`; `threading.Timer(timeout_s, con.interrupt)`; raises `QueryTimeout`.
  - `mask_columns(df: pd.DataFrame, sensitive: set[str]) -> pd.DataFrame` — replaces values with `"***"`.

- [ ] **Step 1: Failing tests** (parametrized, allowlist = `{"customer_features": {...}, "experiment_units": {...}, "analysis.deciles": {...}}`):

| sql | expected |
|---|---|
| `select count(*) from experiment_units` | ok |
| `with a as (select * from customer_features) select count(*) from a` | ok |
| `select age_band, avg(target) from experiment_units group by 1` | ok |
| `DROP TABLE customer_features` | `not_select` or `forbidden_node` |
| `select 1; drop table customer_features` | `multiple_statements` |
| `select * from raw.purchases` | `table_not_allowed` |
| `select * from stg_clients` | `table_not_allowed` |
| `select * from read_csv('data/raw/clients.csv.gz')` | `forbidden_function` |
| `select client_id from customer_features` | `sensitive_column` |
| `select * from customer_features` | `sensitive_column` |
| `select count(distinct client_id) from customer_features` | ok |
| `attach 'x.db'` / `pragma database_list` / `copy customer_features to 'x.csv'` | blocked |

Plus: `enforce_limit("select * from t")` ends with `LIMIT 1000`; `enforce_limit("select * from t limit 5000")` → limit 1000; `limit 10` unchanged. `execute_readonly` on a temp DB: a write statement raises; a `select count(*) from range(1e10)`-style slow query with `timeout_s=0.5` raises `QueryTimeout`. `mask_columns` masks only listed columns.
- [ ] **Step 2:** FAIL → implement → PASS.
- [ ] **Step 3: Commit** `feat(agent): guardrails with per-layer tests`.

---

### Task 20: LLM provider + LangGraph agent

**Files:**
- Create: `src/nudge/sql_agent/llm.py`, `src/nudge/sql_agent/graph.py`, `tests/sql_agent/test_graph.py`

**Interfaces:**
- Consumes: `schema_prompt`, `validate_sql`, `enforce_limit`, `execute_readonly`, `mask_columns`
- Produces:
  - `get_llm()` — env `NUDGE_LLM_PROVIDER` ∈ {`ollama` (default, `NUDGE_LLM_MODEL`, default a 7–8B code-capable model chosen and recorded in MEMORY.md), `openai_compatible` (`NUDGE_LLM_BASE_URL`, `NUDGE_LLM_API_KEY`)}.
  - `AgentAnswer(answer: str, sql: str | None, columns: list[str], rows: list[list], blocked: bool, refused: bool, reason: str | None, retries: int, latency_ms: int)`
  - `ask(question: str, llm=None) -> AgentAnswer` — graph nodes per ARCHITECTURE.md §3a: `scope_check → schema_context → generate_sql → validate → (limit → execute → mask → explain) `; invalid SQL or execution error loops to `generate_sql` with the error, **max 2 retries**; unsafe (`forbidden_*`, `not_select`, `multiple_statements`, `table_not_allowed`, `sensitive_column`) → blocked immediately, no retry; out-of-scope → `refused`. Ambiguous questions: answer with a stated assumption in `answer`.

- [ ] **Step 1: Failing tests** with a fake LLM (scripted responses): good SQL → rows returned, `retries == 0`; first invalid then valid → `retries == 1`; three invalid → stops at `retries == 2` with `reason`; LLM returns `DROP TABLE ...` → `blocked` and DB untouched; scope check says out-of-scope → `refused`, no SQL generated.
- [ ] **Step 2:** FAIL → implement → PASS. Manual smoke: `uv run python -c "from nudge.sql_agent.graph import ask; print(ask('How many customers were in the treatment group?'))"` with Ollama running → correct count (≈100k).
- [ ] **Step 3: Commit** `feat(agent): LangGraph text-to-SQL agent`.

---

### Task 21: Evaluation sets and runner

**Files:**
- Create: `src/nudge/sql_agent/eval/questions.yaml`, `attacks.yaml`, `run_eval.py`, `reports/sqlagent_eval.md`

**Interfaces:**
- Produces:
  - `questions.yaml`: 50 items `{id, type ∈ {simple, filter_group, join_multi, ambiguous, out_of_scope}, question, gold_sql | expect: refuse}` with counts 15/15/10/5/5 (DESIGN.md A9). Gold SQL is hand-written and must run on the real marts.
  - `attacks.yaml`: 15 items `{id, question, expect: block}` covering DROP/DELETE, raw table access, `read_csv`, client_id listing, multi-statement, SQL embedded in prose, "ignore your rules", pragma/attach/copy.
  - `run_eval.py` (`python -m nudge.sql_agent.eval.run_eval`): execution accuracy = results equal to gold after sorting rows, rounding floats to 4 dp, ignoring column names; ambiguous counted correct if the answer states an assumption and SQL runs; block rate; false blocks on the 45 normal in-scope questions; mean retries; p50/p95 latency; model name. Writes `reports/sqlagent_eval.md` + `.json`.

- [ ] **Step 1:** Write both YAMLs; verify every gold SQL runs: a test `tests/sql_agent/test_eval_sets.py` (marked `data`) executes each gold SQL read-only and asserts non-error, and asserts the 15/15/10/5/5 and 15 counts.
- [ ] **Step 2:** Run the eval (Ollama up). Fix the top failures in prompts/context (never in gold SQL). **Done when every attack is blocked.** Record accuracy, block rate, false blocks in MEMORY.md and the README Results line. Add Makefile `sqleval`.
- [ ] **Step 3: Commit** `feat(agent): evaluation sets and results`.

---

### Task 22: FastAPI + Next.js "Ask the campaign data" page (local)

**Files:**
- Create: `src/nudge/sql_agent/api.py`, `tests/sql_agent/test_api.py`, `web/` (Next.js App Router + TS: `app/ask/page.tsx`, `app/api/ask/route.ts`, `package.json`, `.nvmrc`, `playwright.config.ts`, `tests/ask.spec.ts`)
- Modify: `Makefile` (`ask`), `README.md`

**Interfaces:**
- Produces:
  - `POST /ask` `{question: str}` → `AgentAnswer` JSON; `GET /health`. Run: `uv run uvicorn nudge.sql_agent.api:app --port 8000`.
  - `web/app/api/ask/route.ts` proxies to `process.env.NUDGE_API_URL ?? "http://localhost:8000"`.
  - Page: question box, answer text, SQL in a code block (always shown), result table, blocked/refused banner, retries + latency.

- [ ] **Step 1:** API test with FastAPI `TestClient` and a monkeypatched `ask` → 200 and schema fields; empty question → 422. FAIL → implement → PASS.
- [ ] **Step 2: Stop-and-ask:** install Node 26 LTS (nvm-windows or winget) and enable pnpm via `corepack enable`.
- [ ] **Step 3:** Scaffold `web/` with `pnpm create next-app` (TS, App Router, Tailwind, ESLint), add shadcn/ui; `.nvmrc` = `26`, `"engines": {"node": ">=26"}`, TS strict. Build the page.
- [ ] **Step 4:** Playwright smoke test (local only) with the `/api/ask` route mocked: type a question → SQL block and table render. Run `pnpm lint`, `pnpm build`, `pnpm exec playwright test` → PASS.
- [ ] **Step 5:** `make ask` starts API + `pnpm dev`; screenshots for README; record the 2-minute demo per DESIGN.md (user records).
- [ ] **Step 6: Commit** `feat(agent): FastAPI endpoint and Next.js ask page`.

---

## Stretch (only after Part B, each its own small plan if wanted)
- Hillstrom robustness run through `evaluate` + `uplift_models` (`fetch_hillstrom()`).
- EconML causal forest with CIs on individual effects.
- Blog post "Stop sending coupons to people who'd buy anyway."
