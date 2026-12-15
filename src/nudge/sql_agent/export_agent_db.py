"""Copy only the tables the Text-to-SQL agent may query into a small DuckDB file for hosting.

Run: uv run python -m nudge.sql_agent.export_agent_db   ->  data/agent.duckdb
The agent reads it when NUDGE_DB_PATH points at it. The file still holds customer-level rows (hashed X5 ids), so it is
never committed or published: the hosted API downloads it from private storage (see app/deploy/agent-api/start.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

from nudge.config import load_config, repo_path
from nudge.sql_agent.schema_context import build_allowlist


def agent_tables(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Schema-qualified tables on the agent's allowlist (bare mart aliases dropped)."""
    return sorted(t for t in build_allowlist(con) if "." in t)


def export(src: Path, dest: Path) -> list[str]:
    dest.unlink(missing_ok=True)
    with duckdb.connect(str(src), read_only=True) as con:
        tables = agent_tables(con)
    with duckdb.connect(str(dest)) as out:
        out.execute(f"attach '{src.as_posix()}' as wh (read_only)")
        for schema in sorted({t.split(".")[0] for t in tables}):
            out.execute(f"create schema if not exists {schema}")
        for t in tables:
            out.execute(f"create table {t} as select * from wh.{t}")
        out.execute("detach wh")
        out.execute("checkpoint")
    return tables


def main() -> None:
    src = repo_path(load_config()["paths"]["warehouse"])
    dest = repo_path("data/agent.duckdb")
    tables = export(src, dest)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{len(tables)} tables -> {dest} ({dest.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
