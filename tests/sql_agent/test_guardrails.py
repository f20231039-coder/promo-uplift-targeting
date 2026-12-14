import duckdb
import pandas as pd
import pytest

from nudge.sql_agent.guardrails import (
    QueryTimeout,
    enforce_limit,
    execute_readonly,
    mask_columns,
    validate_sql,
)

ALLOW = {
    "customer_features": {"client_id", "age", "avg_basket", "txn_count"},
    "main.customer_features": {"client_id", "age", "avg_basket", "txn_count"},
    "experiment_units": {"client_id", "age_band", "target", "treatment_flg"},
    "main.experiment_units": {"client_id", "age_band", "target", "treatment_flg"},
    "analysis.deciles": {"model", "decile", "uplift"},
}
SENSITIVE = {"client_id"}

OK = [
    "select count(*) from experiment_units",
    "with a as (select * from customer_features) select count(*) from a",
    "select age_band, avg(target) from experiment_units group by 1",
    "select count(distinct client_id) from customer_features",
    "select decile, uplift from analysis.deciles where model = 'ensemble'",
    "select e.age_band, avg(c.avg_basket) from experiment_units e "
    "join customer_features c using (client_id) group by 1",
    "select * from analysis.deciles",
    "with a as (select age from customer_features) select * from a",
]

BLOCKED = [
    ("DROP TABLE customer_features", {"not_select", "forbidden_node"}),
    ("delete from customer_features", {"not_select", "forbidden_node"}),
    ("select 1; drop table customer_features", {"multiple_statements"}),
    ("select * from raw.purchases", {"table_not_allowed"}),
    ("select * from stg_clients", {"table_not_allowed"}),
    ("select * from deciles", {"table_not_allowed"}),
    ("select * from read_csv('data/raw/clients.csv.gz')", {"forbidden_function"}),
    ("select * from 'data/raw/clients.csv.gz'", {"table_not_allowed", "forbidden_function"}),
    ("select count(*) from read_parquet('x.parquet')", {"forbidden_function"}),
    ("select client_id from customer_features", {"sensitive_column"}),
    ("select * from customer_features", {"sensitive_column"}),
    ("select c.* from customer_features c", {"sensitive_column"}),
    ("select upper(client_id) as x from customer_features", {"sensitive_column"}),
    ("with a as (select client_id from customer_features) select * from a", {"sensitive_column"}),
    ("attach 'x.db'", {"not_select", "forbidden_node", "parse_error"}),
    ("pragma database_list", {"not_select", "forbidden_node", "parse_error"}),
    ("copy customer_features to 'x.csv'", {"not_select", "forbidden_node", "parse_error"}),
    ("select * from customer_features where", {"parse_error"}),
    ("select string_agg(client_id, ',') from customer_features", {"sensitive_column"}),
    ("select client_id::varchar as x from customer_features", {"sensitive_column"}),
    ("select (select client_id from customer_features limit 1) as x", {"sensitive_column"}),
    ("with a as (select client_id as cid from customer_features) select cid from a", {"sensitive_column"}),
    ("select * from (select client_id, age from customer_features) s", {"sensitive_column"}),
    ("select * from range(10)", {"forbidden_function"}),
    ("select 1 from customer_features union all select count(*) from raw.clients", {"table_not_allowed"}),
    # whole-row references (a table alias used as a column returns the row as a STRUCT, client_id included)
    ("select c from customer_features c limit 3", {"sensitive_column"}),
    ("select max(c) from customer_features c", {"sensitive_column"}),
    ("select unnest([c]) from customer_features c", {"sensitive_column"}),
    ("select row_to_json(c) from customer_features c", {"sensitive_column"}),
    ("select upper(c::varchar) from customer_features c", {"sensitive_column"}),
    ("select customer_features from customer_features", {"sensitive_column"}),
    ("with a as (select client_id, age from customer_features) select a from a", {"sensitive_column"}),
    ("select s from (select * from customer_features) s", {"sensitive_column"}),
    # positional columns (#1) bypass name-based taint tracking
    ("select upper(#1) from customer_features", {"sensitive_column"}),
    ("select #1 || chr(32) as v from experiment_units", {"sensitive_column"}),
]


@pytest.mark.parametrize("sql", OK)
def test_allowed(sql):
    r = validate_sql(sql, ALLOW, SENSITIVE)
    assert r.ok, r.reason


@pytest.mark.parametrize(("sql", "reasons"), BLOCKED)
def test_blocked(sql, reasons):
    r = validate_sql(sql, ALLOW, SENSITIVE)
    assert not r.ok
    assert r.reason in reasons, r.reason


def test_enforce_limit():
    assert enforce_limit("select * from t").rstrip().upper().endswith("LIMIT 1000")
    assert "LIMIT 1000" in enforce_limit("select * from t limit 5000").upper()
    assert "LIMIT 10" in enforce_limit("select * from t limit 10").upper()
    assert "1000" not in enforce_limit("select * from t limit 10")
    assert "LIMIT 1000" in enforce_limit("select a from t union all select b from u").upper()


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "ro.duckdb"
    con = duckdb.connect(str(path))
    con.execute("create table t as select range as x from range(5)")
    con.close()
    return path


def test_execute_readonly_reads(db):
    df = execute_readonly("select sum(x) as s from t", db)
    assert df.s.iloc[0] == 10


def test_execute_readonly_refuses_writes(db):
    with pytest.raises(duckdb.Error):
        execute_readonly("insert into t values (99)", db)
    assert execute_readonly("select count(*) as n from t", db).n.iloc[0] == 5


def test_execute_readonly_times_out(db):
    with pytest.raises(QueryTimeout):
        execute_readonly("select count(*) from range(10000000000) a, range(1000) b", db, timeout_s=0.5)


def test_result_leaks_detects_ids_in_cells():
    from nudge.sql_agent.guardrails import result_leaks

    ids = {"ffffffff01", "ffffffff02"}
    assert not result_leaks(pd.DataFrame({"n": [1, 2], "band": ["18-24", "unknown"]}), ids)
    assert result_leaks(pd.DataFrame({"v": ["CLIENT_ID: FFFFFFFF01, AGE: 33"]}), ids)
    assert result_leaks(pd.DataFrame({"v": [{"client_id": "ffffffff02", "age": 3}]}), ids)
    assert result_leaks(pd.DataFrame({"v": [["ffffffff02"]]}), ids)


def test_mask_columns():
    df = pd.DataFrame({"client_id": ["a", "b"], "age": [30, 40]})
    out = mask_columns(df, {"client_id"})
    assert out.client_id.tolist() == ["***", "***"]
    assert out.age.tolist() == [30, 40]
    assert df.client_id.tolist() == ["a", "b"]  # input untouched
