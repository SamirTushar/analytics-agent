"""Lazily-initialized singletons shared across requests."""
from __future__ import annotations

from data_layer.duckdb_client import DuckDBClient
from memory.stores import PersonStore
from store.run_store import RunStore

_db: DuckDBClient | None = None
_runs: RunStore | None = None
_person: PersonStore | None = None


def get_db() -> DuckDBClient:
    global _db
    if _db is None:
        _db = DuckDBClient(read_only=True)
    return _db


def get_runs() -> RunStore:
    global _runs
    if _runs is None:
        _runs = RunStore()
    return _runs


def get_person() -> PersonStore:
    global _person
    if _person is None:
        _person = PersonStore()
    return _person
