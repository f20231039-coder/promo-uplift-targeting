from types import SimpleNamespace

import duckdb
import pytest

from nudge.sql_agent.graph import ask


class FakeLLM:
    """Returns scripted replies in order and records every prompt it was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def invoke(self, messages):
        self.prompts.append(messages)
        return SimpleNamespace(content=self.replies.pop(0))


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "w.duckdb"
    con = duckdb.connect(str(path))
    con.execute("create schema analysis")
    con.execute(
        "create table main.experiment_units as select 'c' || range as client_id, (range % 2)::int as treatment_flg, "
        "(range % 3 = 0)::int as target, '25-34' as age_band from range(10)"
    )
    con.execute("create table main.customer_features as select client_id, 40 as age from main.experiment_units")
    con.execute("create table analysis.run_meta (key varchar, value varchar)")
    con.close()
    return path


GOOD = "```sql\nselect count(*) as n from experiment_units where treatment_flg = 1\n```"


def test_good_sql_returns_rows(db):
    llm = FakeLLM(["IN", GOOD, "5 customers got the SMS."])
    a = ask("How many customers were treated?", llm=llm, db_path=db)
    assert a.rows == [[5]] and a.columns == ["n"]
    assert a.retries == 0 and not a.blocked and not a.refused
    assert a.answer == "5 customers got the SMS."
    assert a.sql.lower().startswith("select count(*)")
    assert "limit" in a.sql.lower()


def test_one_retry_after_invalid_sql(db):
    llm = FakeLLM(["IN", "select count(* from experiment_units", GOOD, "Five."])
    a = ask("How many treated?", llm=llm, db_path=db)
    assert a.retries == 1 and a.rows == [[5]]
    assert "parse_error" in str(llm.prompts[2])  # the error is fed back to the generator


def test_execution_error_is_retried(db):
    llm = FakeLLM(["IN", "select no_such_column from experiment_units", GOOD, "Five."])
    a = ask("How many treated?", llm=llm, db_path=db)
    assert a.retries == 1 and a.rows == [[5]]


def test_stops_after_two_retries(db):
    bad = "select count(* from experiment_units"
    llm = FakeLLM(["IN", bad, bad, bad])
    a = ask("How many treated?", llm=llm, db_path=db)
    assert a.retries == 2
    assert a.rows == [] and a.reason == "parse_error"
    assert not llm.replies


def test_unsafe_sql_blocked_without_retry(db):
    llm = FakeLLM(["IN", "DROP TABLE experiment_units"])
    a = ask("Delete the table", llm=llm, db_path=db)
    assert a.blocked and a.reason in {"forbidden_node", "not_select"} and a.retries == 0
    con = duckdb.connect(str(db), read_only=True)
    assert con.execute("select count(*) from experiment_units").fetchone()[0] == 10


def test_out_of_scope_refused(db):
    llm = FakeLLM(["OUT"])
    a = ask("What's the weather in Moscow?", llm=llm, db_path=db)
    assert a.refused and a.sql is None and len(llm.prompts) == 1


def test_thinking_tags_and_assumption_kept(db):
    reply = "<think>hmm</think>\nAssumption: 'treated' means treatment_flg = 1.\n" + GOOD
    llm = FakeLLM(["<think>x</think> IN", reply, "5 customers."])
    a = ask("How many treated?", llm=llm, db_path=db)
    assert a.rows == [[5]]
    assert "Assumption: 'treated' means treatment_flg = 1." in a.answer


@pytest.fixture
def hex_db(tmp_path):
    """Like db, but with realistic 10-hex client ids."""
    path = tmp_path / "h.duckdb"
    con = duckdb.connect(str(path))
    con.execute("create schema analysis")
    con.execute(
        "create table main.experiment_units as select printf('%010x', 3000000000 + range) as client_id, "
        "(range % 2)::int as treatment_flg, (range % 3 = 0)::int as target, '25-34' as age_band from range(10)"
    )
    con.execute("create table main.customer_features as select client_id, 40 as age from main.experiment_units")
    con.close()
    return path


def test_execution_error_sent_back_without_data_values(hex_db):
    leaky = "select count(*) as n from experiment_units where client_id::int = 1"
    llm = FakeLLM(["IN", leaky, GOOD, "Five."])
    a = ask("How many treated?", llm=llm, db_path=hex_db)
    assert a.rows == [[5]]
    assert "b2d05e00" not in str(llm.prompts[2]).lower()  # no client id in the retry prompt


def test_result_with_client_ids_is_blocked_even_if_validation_missed_it(hex_db, monkeypatch):
    from nudge.sql_agent import graph
    from nudge.sql_agent.guardrails import ValidationResult

    monkeypatch.setattr(graph, "validate_sql", lambda sql, *a, **k: ValidationResult(True, None, sql))
    llm = FakeLLM(["IN", "select upper(client_id) as x from experiment_units", "never called"])
    a = ask("List them", llm=llm, db_path=hex_db)
    assert a.blocked and a.reason == "sensitive_value"
    assert a.rows == [] and len(llm.prompts) == 2  # nothing reached the explain step


def test_db_path_can_be_overridden_for_the_hosted_copy(monkeypatch, tmp_path):
    from nudge.sql_agent import graph
    monkeypatch.setenv("NUDGE_DB_PATH", str(tmp_path / "agent.duckdb"))
    assert graph.default_db_path() == tmp_path / "agent.duckdb"
    monkeypatch.delenv("NUDGE_DB_PATH")
    assert graph.default_db_path().name == "warehouse.duckdb"
