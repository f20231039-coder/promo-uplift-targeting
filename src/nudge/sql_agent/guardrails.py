"""Safety layers for LLM-written SQL. Each layer is independent and tested on its own.

1. validate_sql   - parse with sqlglot; one SELECT only; no write/admin nodes; no file/table functions;
                    only allowlisted tables; sensitive columns only inside COUNT(...) in the final output.
2. enforce_limit  - cap the number of rows returned.
3. execute_readonly - read-only DuckDB connection with external access off and a timeout.
4. mask_columns / result_leaks - last line of defence: blank sensitive columns, and refuse any result whose
                    cells still contain a real sensitive value.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd
import sqlglot
from sqlglot import exp

DIALECT = "duckdb"
FORBIDDEN_NODES = tuple(
    getattr(exp, name)
    for name in (
        "Insert", "Update", "Delete", "Create", "Drop", "Alter", "Command", "Pragma", "Copy", "Attach", "Detach",
        "Merge", "Set", "Use", "TruncateTable", "LoadData", "Install", "Export", "Grant", "Transaction", "Commit",
        "Rollback",
    )
    if hasattr(exp, name)
)
FORBIDDEN_FUNCTION_PREFIXES = (
    "read_", "glob", "query_table", "query", "sniff_csv", "parquet_", "csv_", "json_scan", "iceberg_", "delta_scan",
    "duckdb_", "pragma_", "getenv", "load", "install", "system", "shell",
)
COUNT_NODES = (exp.Count, exp.ApproxDistinct)


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    reason: str | None
    sql: str


class QueryTimeout(RuntimeError):
    """The query ran longer than the allowed time and was interrupted."""


def _func_name(node: exp.Func) -> str:
    return (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()


def _from_sources(select: exp.Select) -> list[exp.Expression]:
    sources = []
    from_ = select.args.get("from_") or select.args.get("from")
    if from_ is not None:
        sources.append(from_.this)
    sources += [j.this for j in select.args.get("joins") or []]
    return sources


def _selects(query: exp.Expression) -> list[exp.Select]:
    """Top-level SELECTs of a query (both sides of UNION/INTERSECT/EXCEPT)."""
    if isinstance(query, exp.Select):
        return [query]
    if isinstance(query, exp.SetOperation):
        return _selects(query.this) + _selects(query.expression)
    if isinstance(query, exp.Subquery):
        return _selects(query.this)
    return []


class _Sensitivity:
    """Tracks which output names can carry individual sensitive values (through CTEs, subqueries and aliases)."""

    def __init__(self, tree: exp.Expression, allowlist: dict[str, set[str]], sensitive: set[str]):
        self.allow = {k.lower(): {c.lower() for c in v} for k, v in allowlist.items()}
        self.ctes = {cte.alias_or_name.lower(): cte.this for cte in tree.find_all(exp.CTE)}
        self.tainted = {s.lower() for s in sensitive}
        for _ in range(10):  # fixpoint over nested CTEs / subqueries
            before = len(self.tainted)
            for select in tree.find_all(exp.Select):
                for proj in select.expressions:
                    if self.leaks(proj, select):
                        self.tainted.add(proj.alias_or_name.lower())
            if len(self.tainted) == before:
                break

    def _source_columns(self, source: exp.Expression, depth: int = 0) -> set[str]:
        if depth > 10:
            return set()
        if isinstance(source, exp.Table):
            name = source.name.lower()
            qualified = f"{source.db}.{name}".lower() if source.db else name
            if not source.db and name in self.ctes:
                return self._query_columns(self.ctes[name], depth + 1)
            return self.allow.get(qualified, set())
        if isinstance(source, exp.Subquery):
            return self._query_columns(source.this, depth + 1)
        return set()

    def _query_columns(self, query: exp.Expression, depth: int) -> set[str]:
        cols: set[str] = set()
        for select in _selects(query):
            for proj in select.expressions:
                if self._is_star(proj):
                    for src in _from_sources(select):
                        cols |= self._source_columns(src, depth + 1)
                else:
                    cols.add(proj.alias_or_name.lower())
        return cols

    @staticmethod
    def _is_star(proj: exp.Expression) -> bool:
        return isinstance(proj, exp.Star) or (isinstance(proj, exp.Column) and isinstance(proj.this, exp.Star))

    def leaks(self, proj: exp.Expression, select: exp.Select) -> bool:
        if self._is_star(proj):
            return any(self._source_columns(src) & self.tainted for src in _from_sources(select))
        for col in proj.find_all(exp.Column):
            if col.name.lower() in self.tainted and not col.find_ancestor(*COUNT_NODES):
                return True
        return False


def validate_sql(sql: str, allowlist: dict[str, set[str]], sensitive: set[str]) -> ValidationResult:
    def fail(reason: str) -> ValidationResult:
        return ValidationResult(False, reason, sql)

    try:
        trees = [t for t in sqlglot.parse(sql, read=DIALECT) if t is not None]
    except sqlglot.errors.ParseError:
        return fail("parse_error")
    if not trees:
        return fail("parse_error")
    if len(trees) > 1:
        return fail("multiple_statements")
    tree = trees[0]

    if isinstance(tree, FORBIDDEN_NODES) or tree.find(*FORBIDDEN_NODES):
        return fail("forbidden_node")
    if not isinstance(tree, exp.Query):
        return fail("not_select")

    for func in tree.find_all(exp.Func):
        if _func_name(func).startswith(FORBIDDEN_FUNCTION_PREFIXES):
            return fail("forbidden_function")
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):  # table-valued functions, file paths as functions
            return fail("forbidden_function")

    allow = {k.lower() for k in allowlist}
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.catalog:
            return fail("table_not_allowed")
        name = table.name.lower()
        if not table.db and name in cte_names:
            continue
        qualified = f"{table.db}.{name}".lower() if table.db else name
        if qualified not in allow:
            return fail("table_not_allowed")

    # Positional columns (#1) and whole-row references (a table alias used as a column, which DuckDB returns as a
    # STRUCT holding every column) both slip past name-based taint tracking, so neither is allowed at all.
    if tree.find(exp.PositionalColumn):
        return fail("sensitive_column")
    relations = set(cte_names)
    for node in tree.find_all(exp.Table, exp.Subquery):
        relations |= {n.lower() for n in (node.alias, getattr(node, "name", "")) if n}
    for col in tree.find_all(exp.Column):
        if not col.table and col.name.lower() in relations:
            return fail("sensitive_column")

    sens = _Sensitivity(tree, allowlist, sensitive)
    for select in _selects(tree):
        if any(sens.leaks(proj, select) for proj in select.expressions):
            return fail("sensitive_column")
    return ValidationResult(True, None, sql)


def enforce_limit(sql: str, max_rows: int = 1000) -> str:
    """Add LIMIT max_rows, or lower an existing larger limit. Assumes sql already passed validate_sql."""
    tree = sqlglot.parse_one(sql, read=DIALECT)
    limit = tree.args.get("limit")
    current = None
    if limit is not None:
        value = limit.expression if isinstance(limit, exp.Limit) else limit
        try:
            current = int(value.name)
        except (ValueError, AttributeError):
            current = None
    if current is None or current > max_rows:
        tree = tree.limit(max_rows, copy=False) if isinstance(tree, exp.Select) else (
            exp.select("*").from_(tree.subquery("q")).limit(max_rows)
        )
    return tree.sql(dialect=DIALECT)


def execute_readonly(sql: str, db_path: Path, timeout_s: float = 10) -> pd.DataFrame:
    """Run sql on a read-only connection with file access disabled; interrupt after timeout_s."""
    con = duckdb.connect(str(db_path), read_only=True, config={"enable_external_access": False})
    timed_out = threading.Event()

    def stop() -> None:
        timed_out.set()
        con.interrupt()

    timer = threading.Timer(timeout_s, stop)
    timer.start()
    try:
        return con.execute(sql).df()
    except duckdb.Error as err:
        if timed_out.is_set():
            raise QueryTimeout(f"query exceeded {timeout_s:g}s") from err
        raise
    finally:
        timer.cancel()
        con.close()


_ID_TOKEN = re.compile(r"[0-9a-f]{10}")


def result_leaks(df: pd.DataFrame, sensitive_values: set[str]) -> bool:
    """Backstop after execution: True if any cell (text, struct or list included) holds a real sensitive value."""
    if not sensitive_values:
        return False
    for col in df.columns:
        for cell in df[col]:
            if cell is None or isinstance(cell, (int, float, bool)):
                continue
            if any(tok in sensitive_values for tok in _ID_TOKEN.findall(str(cell).lower())):
                return True
    return False


def scrub_error(message: str) -> str:
    """Keep only the first line of a database error and blank quoted literals, which can carry data values."""
    first = message.splitlines()[0] if message else ""
    return re.sub(r"'[^']*'", "'…'", first)


def mask_columns(df: pd.DataFrame, sensitive: set[str]) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if str(col).lower() in {s.lower() for s in sensitive}:
            out[col] = "***"
    return out
