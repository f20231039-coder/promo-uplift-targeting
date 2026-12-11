"""Helpers for notebooks: run SQL against the warehouse (read-only)."""

from __future__ import annotations

import pandas as pd

from nudge.db import connect


def query(sql: str) -> pd.DataFrame:
    with connect(read_only=True) as con:
        return con.execute(sql).df()
