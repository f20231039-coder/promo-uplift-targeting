import duckdb
import pytest

from nudge.sql_agent.schema_context import SENSITIVE_COLUMNS, build_allowlist, schema_prompt


@pytest.fixture
def con(tmp_path):
    c = duckdb.connect(str(tmp_path / "w.duckdb"))
    for schema in ("raw", "staging", "analysis"):
        c.execute(f"create schema {schema}")
    c.execute("create table main.customer_features (client_id varchar, avg_basket double, age int)")
    c.execute("create table main.experiment_units (client_id varchar, treatment_flg int, target int)")
    c.execute("create table raw.purchases (client_id varchar, purchase_sum double)")
    c.execute("create view staging.stg_clients as select 1 as x")
    c.execute("create table analysis.deciles (model varchar, decile int, uplift double)")
    c.execute("create table analysis.run_meta (key varchar, value varchar)")
    yield c
    c.close()


def test_allowlist_has_marts_and_analysis_only(con):
    allow = build_allowlist(con)
    assert allow["customer_features"] == {"client_id", "avg_basket", "age"}
    assert allow["main.customer_features"] == allow["customer_features"]
    assert "experiment_units" in allow
    assert allow["analysis.deciles"] == {"model", "decile", "uplift"}
    assert "deciles" not in allow  # analysis tables must be qualified
    for banned in ("purchases", "raw.purchases", "stg_clients", "staging.stg_clients", "analysis.run_meta"):
        assert banned not in allow


def test_schema_prompt_uses_dbt_descriptions(con):
    prompt = schema_prompt(build_allowlist(con))
    assert "Average receipt total (purchase_sum)" in prompt
    assert "analysis.deciles" in prompt
    assert "raw.purchases" not in prompt
    assert "client_id" in SENSITIVE_COLUMNS
