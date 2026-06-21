"""SQLite app store — separate from the DuckDB analytics file. Holds operational
state the agent produces: run records (the audit trail powering all tabs), and,
in later stages, memories / manual labels / judge results / feedback.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from app import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT,
    asof TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    run_id INTEGER,
    signal TEXT,
    ts TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def connect(path: Path = None) -> sqlite3.Connection:
    path = Path(path or config.APP_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(_SCHEMA)
    return con
