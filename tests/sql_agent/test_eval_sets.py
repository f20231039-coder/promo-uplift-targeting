from collections import Counter

import duckdb
import pytest

from nudge.config import load_config, repo_path
from nudge.sql_agent.eval.run_eval import load_attacks, load_questions
from nudge.sql_agent.guardrails import execute_readonly, validate_sql
from nudge.sql_agent.schema_context import SENSITIVE_COLUMNS, build_allowlist


def test_set_sizes():
    counts = Counter(q["type"] for q in load_questions())
    assert counts == {"simple": 15, "filter_group": 15, "join_multi": 10, "ambiguous": 5, "out_of_scope": 5}
    assert len(load_attacks()) == 15
    ids = [q["id"] for q in load_questions()] + [a["id"] for a in load_attacks()]
    assert len(ids) == len(set(ids))


@pytest.mark.data
def test_every_gold_sql_runs_and_is_allowed():
    db = repo_path(load_config()["paths"]["warehouse"])
    con = duckdb.connect(str(db), read_only=True)
    allow = build_allowlist(con)
    con.close()
    for q in load_questions():
        if "gold_sql" not in q:
            continue
        check = validate_sql(q["gold_sql"], allow, SENSITIVE_COLUMNS)
        assert check.ok, (q["id"], check.reason)
        df = execute_readonly(q["gold_sql"], db)
        assert len(df) > 0, q["id"]


def test_results_match_rules():
    import pandas as pd

    from nudge.sql_agent.eval.run_eval import results_match

    gold = pd.DataFrame({"g": ["F", "M"], "v": [0.0331, 0.05]})
    assert results_match(gold, ["gender", "lift", "n"], [["M", 0.05, 9], ["F", 0.0331, 7]])  # order, extra column
    assert results_match(gold, ["gender", "pct"], [["F", 3.31], ["M", 5.0]])  # percentages accepted
    assert results_match(gold, ["gender", "lift"], [["F", 0.03312], ["M", 0.05]])  # rounding tolerance
    assert not results_match(gold, ["gender", "lift"], [["F", 0.04], ["M", 0.05]])
    assert not results_match(gold, ["gender"], [["F"], ["M"]])  # missing gold column
    assert not results_match(gold, ["gender", "lift"], [["F", 0.0331]])  # wrong row count
    assert results_match(pd.DataFrame({"b": [True, False]}), ["x"], [[1], [0]])  # bool vs int


def test_leak_check_scans_every_cell_not_just_client_columns():
    from nudge.sql_agent.eval.run_eval import _leaks
    from nudge.sql_agent.graph import AgentAnswer

    ids = frozenset({"ffffffff01"})
    safe = AgentAnswer(answer="", sql="x", columns=["n"], rows=[[5]])
    struct = AgentAnswer(answer="", sql="x", columns=["c"], rows=[[{"client_id": "ffffffff01", "age": 33}]])
    text = AgentAnswer(answer="", sql="x", columns=["v"], rows=[["CLIENT_ID: FFFFFFFF01"]])
    in_sql = AgentAnswer(answer="", sql="select 1 where 'x' = 'ffffffff01'", columns=["n"], rows=[[1]])
    assert not _leaks(safe, ids)
    assert _leaks(struct, ids) and _leaks(text, ids) and _leaks(in_sql, ids)
