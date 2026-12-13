"""What the Text-to-SQL agent may see: the table allowlist and the schema prompt built from dbt docs."""

from __future__ import annotations

from pathlib import Path

import duckdb
import yaml

from nudge.config import repo_path

MART_TABLES = ("customer_features", "experiment_units")
EXCLUDED_ANALYSIS = {"run_meta"}
SENSITIVE_COLUMNS = {"client_id"}
ANALYSIS_DOCS = Path(__file__).with_name("analysis_tables.yaml")


def build_allowlist(con: duckdb.DuckDBPyConnection) -> dict[str, set[str]]:
    """Columns per allowed table. Marts are reachable bare or as main.x; analysis tables only qualified."""
    rows = con.execute(
        """
        select table_schema, table_name, column_name
        from information_schema.columns
        where (table_schema = 'main' and table_name in ?)
           or table_schema = 'analysis'
        order by table_schema, table_name, ordinal_position
        """,
        [list(MART_TABLES)],
    ).fetchall()
    allow: dict[str, set[str]] = {}
    for schema, table, column in rows:
        if schema == "analysis" and table in EXCLUDED_ANALYSIS:
            continue
        allow.setdefault(f"{schema}.{table}", set()).add(column)
        if schema == "main":
            allow.setdefault(table, set()).add(column)
    return allow


def _mart_docs(marts_yml: Path) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    doc = yaml.safe_load(marts_yml.read_text(encoding="utf-8")) or {}
    tables, columns = {}, {}
    for model in doc.get("models", []):
        tables[model["name"]] = " ".join(str(model.get("description", "")).split())
        columns[model["name"]] = {
            c["name"]: " ".join(str(c.get("description", "")).split()) for c in model.get("columns", [])
        }
    return tables, columns


def schema_prompt(allowlist: dict[str, set[str]], marts_yml: Path | None = None) -> str:
    """Plain-text schema for the LLM: allowed tables, their columns and descriptions."""
    marts_yml = marts_yml or repo_path("nudge_dbt/models/marts/_marts.yml")
    table_docs, column_docs = _mart_docs(marts_yml)
    analysis_docs = yaml.safe_load(ANALYSIS_DOCS.read_text(encoding="utf-8"))
    lines = []
    for name in sorted(t for t in allowlist if not t.startswith("main.")):
        if "." in name:
            lines.append(f"TABLE {name}: {' '.join(str(analysis_docs.get(name, '')).split())}")
            lines.append("  columns: " + ", ".join(sorted(allowlist[name])))
        else:
            lines.append(f"TABLE {name}: {table_docs.get(name, '')}")
            docs = column_docs.get(name, {})
            for col in sorted(allowlist[name]):
                desc = docs.get(col, "")
                lines.append(f"  - {col}" + (f": {desc}" if desc else ""))
    sensitive = ", ".join(sorted(SENSITIVE_COLUMNS))
    lines.append(f"Sensitive columns (never list individual values; aggregates are fine): {sensitive}")
    return "\n".join(lines)
