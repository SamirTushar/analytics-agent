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
CREATE TABLE IF NOT EXISTS person_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT UNIQUE,
    confidence REAL DEFAULT 0.6,
    status TEXT DEFAULT 'active',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS review_cases (
    id TEXT PRIMARY KEY,
    dim TEXT,
    question TEXT,
    answer TEXT
);
CREATE TABLE IF NOT EXISTS manual_labels (
    case_id TEXT PRIMARY KEY,
    verdict TEXT,
    critique TEXT,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS judge_results (
    run_id INTEGER,
    case_id TEXT,
    judge_id TEXT,
    verdict TEXT,
    critique TEXT,
    ts TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS alignment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    precision REAL,
    recall REAL,
    n INTEGER,
    total INTEGER,
    ts TEXT DEFAULT CURRENT_TIMESTAMP
);
-- V2 versioned, editable config. One active row per asset; runs are badged with the
-- version that produced them. Seeded from code constants on first run.
CREATE TABLE IF NOT EXISTS prompt_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    active INTEGER DEFAULT 0,
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS semantic_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    active INTEGER DEFAULT 0,
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS judge_prompt_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    judge_id TEXT NOT NULL,
    content TEXT NOT NULL,
    active INTEGER DEFAULT 0,
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

# Seeded once so the agent has a starting picture of the user (matches the prototype).
PERSON_SEED = [
    "Role: Director of Agentic Platforms",
    "Prefers numbers-led answers",
]


def connect(path: Path = None) -> sqlite3.Connection:
    path = Path(path or config.APP_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(_SCHEMA)
    return con
