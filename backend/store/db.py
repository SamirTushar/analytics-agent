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
-- Overnight cockpit: the expert's open-coding over LOGGED RUNS (distinct from
-- manual_labels, which is keyed to the seed review-set cases).
CREATE TABLE IF NOT EXISTS run_annotations (
    run_id INTEGER PRIMARY KEY,
    verdict TEXT,
    note TEXT DEFAULT '',
    failure_mode TEXT DEFAULT '',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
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
-- V2 Eval Studio (separate product, shared store). Review→candidate→promotion gates→library.
CREATE TABLE IF NOT EXISTS candidate_annotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_key TEXT,          -- run id or review-case id this annotation is about
    question TEXT,
    answer TEXT,
    dim TEXT DEFAULT '',
    reviewer TEXT DEFAULT 'reviewer',
    verdict TEXT,           -- PASS | FAIL
    critique TEXT DEFAULT '',
    status TEXT DEFAULT 'candidate',  -- candidate | promoted | rejected
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS library_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    annotation_id INTEGER,
    question TEXT,
    answer TEXT,
    dim TEXT DEFAULT '',
    verdict TEXT,
    critique TEXT,
    active INTEGER DEFAULT 1,
    provenance_json TEXT DEFAULT '{}',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS gold_set (
    case_id TEXT PRIMARY KEY,
    question TEXT,
    answer TEXT,
    verdict TEXT
);
CREATE TABLE IF NOT EXISTS promotion_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    annotation_id INTEGER,
    action TEXT,            -- promoted | rejected | rolled_back
    gates_json TEXT DEFAULT '{}',
    actor TEXT DEFAULT '',
    ts TEXT DEFAULT CURRENT_TIMESTAMP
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
