"""DuckDB connection helpers and the `analysis` schema store."""

from __future__ import annotations

import duckdb
import pandas as pd

from nudge.config import load_config, repo_path


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    cfg = load_config()
    path = repo_path(cfg["paths"]["warehouse"])
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path), read_only=read_only)
    con.execute(f"set memory_limit = '{cfg['duckdb']['memory_limit']}'")
    con.execute(f"set threads = {int(cfg['duckdb']['threads'])}")
    con.execute("set enable_progress_bar = false")
    return con


def save_table(df: pd.DataFrame, name: str, schema: str = "analysis") -> None:
    with connect() as con:
        con.execute(f"create schema if not exists {schema}")
        con.register("_df", df)
        con.execute(f"create or replace table {schema}.{name} as select * from _df")
        con.unregister("_df")


def read_table(name: str, schema: str = "analysis") -> pd.DataFrame:
    with connect(read_only=True) as con:
        return con.sql(f"select * from {schema}.{name}").df()
