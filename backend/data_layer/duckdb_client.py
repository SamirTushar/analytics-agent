"""DuckDB access. A read-only connection is used for the agent's generated SQL
(the agent only ever SELECTs); the tool — not the model — touches the real data.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

import duckdb

from app import config


class DuckDBClient:
    def __init__(self, path: Path = None, read_only: bool = True):
        self.path = str(path or config.DUCKDB_PATH)
        self.read_only = read_only
        self._con = None

    def con(self):
        if self._con is None:
            self._con = duckdb.connect(self.path, read_only=self.read_only)
        return self._con

    def explain(self, sql: str) -> None:
        """Raises duckdb errors if the SQL does not parse/plan."""
        self.con().execute(f"EXPLAIN {sql}")

    def run_select(self, sql: str) -> Tuple[List[str], List[tuple]]:
        cur = self.con().execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        return cols, rows

    def row_count(self, table: str = None) -> int:
        table = table or config.TABLE
        try:
            return self.con().execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:
            return 0

    def tables(self) -> List[str]:
        rows = self.con().execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='main'"
        ).fetchall()
        return [r[0] for r in rows]
