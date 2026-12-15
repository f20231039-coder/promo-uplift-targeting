"""Text-to-SQL agent: scope_check -> generate_sql -> validate -> execute (limit, read-only, mask) -> explain.

Invalid SQL or an execution error goes back to generate_sql with the error (max 2 retries).
Unsafe SQL is blocked at once, with no retry. Out-of-scope questions are refused before any SQL is written.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, TypedDict

import duckdb
from langgraph.graph import END, StateGraph

from nudge.config import load_config, repo_path
from nudge.sql_agent.guardrails import (
    QueryTimeout,
    enforce_limit,
    execute_readonly,
    mask_columns,
    result_leaks,
    scrub_error,
    validate_sql,
)
from nudge.sql_agent.schema_context import SENSITIVE_COLUMNS, build_allowlist, schema_prompt

MAX_RETRIES = 2
UNSAFE = {"not_select", "multiple_statements", "forbidden_node", "forbidden_function", "table_not_allowed",
          "sensitive_column", "sensitive_value"}
REASON_TEXT = {
    "not_select": "only read-only SELECT queries are allowed",
    "multiple_statements": "only one statement is allowed",
    "forbidden_node": "the query tries to change data or settings",
    "forbidden_function": "the query tries to read files or use a table function",
    "table_not_allowed": "the query uses a table outside the campaign marts and analysis tables",
    "sensitive_column": "the query would list individual customer IDs",
    "sensitive_value": "the result contained individual customer IDs",
}

SCOPE_PROMPT = """You decide if a question can be answered with SQL over a retail SMS-campaign database.
The database has: customers' pre-campaign features, the randomized SMS experiment (who got the SMS, who bought),
experiment readout statistics, customer segments, uplift model scores and quality, targeting policy and profit
curves, quadrants, SHAP drivers and power analysis.
Reply with exactly one word: IN if the question is about this data (including requests that would be unsafe or
not allowed - those are handled later), OUT if it is about anything else (general knowledge, weather, coding help,
chit-chat, other companies)."""

SQL_PROMPT = """You write one DuckDB SQL SELECT query that answers the user's question.

Rules:
- Use only these tables and columns:
{schema}
- One SELECT statement only (WITH ... SELECT is fine). Never modify data.
- Never output individual client_id values; counting them is fine.
- Proportions are stored as 0-1 numbers (0.033 = 3.3 percentage points), EXCEPT columns ending in _pp,
  which are already in percentage points (mde_pp = 1 means 1 pp). Money is roubles (original).
- In analysis.* tables, filter split = 'test' for model results unless the user asks otherwise, and
  sms_cost_level = 'mid' for profit unless asked otherwise.
- Give columns short readable aliases. Round decimals with round(x, 4).
- If the question is ambiguous, pick the most reasonable reading and write one line before the SQL:
  Assumption: <what you assumed>
- Put the SQL in a ```sql code block. No other text."""

EXPLAIN_PROMPT = """You explain a SQL result to a marketing manager in 1-3 short sentences.
Use the numbers in the result. Proportions are 0-1 (0.033 = 3.3 pp). Money is roubles (original); SMS costs and
margins are assumptions. Do not mention SQL or table names.
Only state what the result shows: no recommendations, advice or claims beyond the numbers.
If the result is empty, say no matching data was found."""


@dataclass
class AgentAnswer:
    answer: str
    sql: str | None
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    blocked: bool = False
    refused: bool = False
    reason: str | None = None
    retries: int = 0
    latency_ms: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


class State(TypedDict, total=False):
    question: str
    in_scope: bool
    assumption: str | None
    sql: str | None
    error: str | None
    reason: str | None
    retries: int
    blocked: bool
    columns: list[str]
    rows: list[list[Any]]
    answer: str


def _strip_think(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def _extract_sql(text: str) -> tuple[str, str | None]:
    text = _strip_think(text)
    assumption = None
    m = re.search(r"^\s*Assumption:\s*(.+)$", text, flags=re.M | re.I)
    if m:
        assumption = "Assumption: " + m.group(1).strip()
    block = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.S | re.I)
    sql = block.group(1) if block else re.sub(r"^\s*Assumption:.*$", "", text, flags=re.M | re.I)
    return sql.strip().rstrip(";").strip(), assumption


@lru_cache(maxsize=4)
def _context(db_path: str) -> tuple[dict[str, frozenset[str]], str]:
    con = duckdb.connect(db_path, read_only=True)
    try:
        allow = build_allowlist(con)
    finally:
        con.close()
    return {k: frozenset(v) for k, v in allow.items()}, schema_prompt(allow)


@lru_cache(maxsize=4)
def _sensitive_values(db_path: str) -> frozenset[str]:
    """Every real client_id, so a result can be checked for ids that slipped past validation."""
    con = duckdb.connect(db_path, read_only=True)
    try:
        rows = con.execute("select distinct lower(client_id) from main.experiment_units").fetchall()
    except duckdb.Error:
        rows = []
    finally:
        con.close()
    return frozenset(r[0] for r in rows if r[0])


def build_graph(llm, db_path: Path):
    allowlist, schema = _context(str(db_path))
    allow = {k: set(v) for k, v in allowlist.items()}

    def scope_check(state: State) -> State:
        reply = _strip_think(llm.invoke([("system", SCOPE_PROMPT), ("user", state["question"])]).content)
        return {"in_scope": not reply.strip().upper().startswith("OUT")}

    def generate_sql(state: State) -> State:
        messages = [("system", SQL_PROMPT.format(schema=schema)), ("user", state["question"])]
        if state.get("error"):
            messages += [
                ("assistant", f"```sql\n{state.get('sql') or ''}\n```"),
                ("user", f"That query failed: {state['error']}\nWrite a corrected query for the same question."),
            ]
        sql, assumption = _extract_sql(llm.invoke(messages).content)
        return {"sql": sql, "assumption": assumption or state.get("assumption"), "error": None, "reason": None}

    def validate(state: State) -> State:
        result = validate_sql(state["sql"], allow, SENSITIVE_COLUMNS)
        if result.ok:
            return {"sql": enforce_limit(state["sql"]), "reason": None}
        if result.reason in UNSAFE:
            return {"reason": result.reason, "blocked": True}
        return {"reason": result.reason, "error": f"{result.reason}: the SQL could not be parsed"}

    def execute(state: State) -> State:
        try:
            df = mask_columns(execute_readonly(state["sql"], db_path), SENSITIVE_COLUMNS)
        except QueryTimeout as err:
            return {"reason": "timeout", "error": f"timeout: {err}. Write a simpler, faster query."}
        except duckdb.Error as err:
            return {"reason": "execution_error", "error": f"execution_error: {scrub_error(str(err))}"}
        if result_leaks(df, _sensitive_values(str(db_path))):
            return {"reason": "sensitive_value", "blocked": True}
        data = json.loads(df.to_json(orient="split", date_format="iso", double_precision=6))
        return {"columns": [str(c) for c in data["columns"]], "rows": data["data"], "reason": None}

    def explain(state: State) -> State:
        preview = {"columns": state["columns"], "rows": state["rows"][:20], "n_rows": len(state["rows"])}
        reply = llm.invoke([
            ("system", EXPLAIN_PROMPT),
            ("user", f"Question: {state['question']}\nResult: {json.dumps(preview, default=str)}"),
        ]).content
        answer = _strip_think(reply)
        if state.get("assumption"):
            answer = f"{state['assumption']}\n{answer}"
        return {"answer": answer}

    def bump_retry(state: State) -> State:
        return {"retries": state.get("retries", 0) + 1}

    def after_check(state: State) -> str:
        if state.get("blocked"):
            return "end"
        if state.get("error"):
            return "retry" if state.get("retries", 0) < MAX_RETRIES else "end"
        return "ok"

    g = StateGraph(State)
    for name, fn in [("scope_check", scope_check), ("generate_sql", generate_sql), ("validate", validate),
                     ("execute", execute), ("explain", explain), ("bump_retry", bump_retry)]:
        g.add_node(name, fn)
    g.set_entry_point("scope_check")
    g.add_conditional_edges("scope_check", lambda s: "in" if s["in_scope"] else "out",
                            {"in": "generate_sql", "out": END})
    g.add_edge("generate_sql", "validate")
    g.add_conditional_edges("validate", after_check, {"ok": "execute", "retry": "bump_retry", "end": END})
    g.add_conditional_edges("execute", after_check, {"ok": "explain", "retry": "bump_retry", "end": END})
    g.add_edge("bump_retry", "generate_sql")
    g.add_edge("explain", END)
    return g.compile()


def default_db_path() -> Path:
    """NUDGE_DB_PATH (e.g. the small hosted copy from export_agent_db) or the full warehouse."""
    return Path(os.environ.get("NUDGE_DB_PATH") or repo_path(load_config()["paths"]["warehouse"]))


def ask(question: str, llm=None, db_path: Path | None = None) -> AgentAnswer:
    start = time.perf_counter()
    if llm is None:
        from nudge.sql_agent.llm import get_llm

        llm = get_llm()
    db_path = Path(db_path) if db_path else default_db_path()
    state: State = build_graph(llm, db_path).invoke({"question": question, "retries": 0}, {"recursion_limit": 25})
    ms = int((time.perf_counter() - start) * 1000)
    if not state.get("in_scope", True):
        return AgentAnswer(
            answer="I can only answer questions about the SMS campaign data (customers, the experiment, uplift "
            "models and targeting).", sql=None, refused=True, reason="out_of_scope", latency_ms=ms)
    if state.get("blocked"):
        reason = state["reason"]
        return AgentAnswer(answer=f"I can't run that query: {REASON_TEXT.get(reason, reason)}.", sql=state.get("sql"),
                           blocked=True, reason=reason, retries=state.get("retries", 0), latency_ms=ms)
    if state.get("error"):
        return AgentAnswer(answer="I couldn't write a working query for that question. Try rephrasing it.",
                           sql=state.get("sql"), reason=state.get("reason"), retries=state.get("retries", 0),
                           latency_ms=ms)
    return AgentAnswer(answer=state["answer"], sql=state["sql"], columns=state["columns"], rows=state["rows"],
                       reason=None, retries=state.get("retries", 0), latency_ms=ms)
