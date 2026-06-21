"""Static SQL validation, reused by the pipeline (before execution) and later by
the L1 assertion suite. v1 enforces the load-bearing safety checks; the full
catalogue from eval-library.md §1 arrives in Stage 4.
"""
from __future__ import annotations

import re
from typing import Tuple

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|grant|create|replace|attach|copy|pragma)\b",
    re.IGNORECASE,
)
_SELECT_START = re.compile(r"^\s*(with|select)\b", re.IGNORECASE)
_SELECT_STAR = re.compile(r"\bselect\s+\*", re.IGNORECASE)  # projection *, not count(*)


def is_select_only(sql: str) -> Tuple[bool, str]:
    if not _SELECT_START.match(sql or ""):
        return False, "query must start with SELECT (or WITH)"
    if _FORBIDDEN.search(sql):
        return False, "query contains a forbidden write/DDL keyword"
    return True, ""


def no_select_star(sql: str) -> Tuple[bool, str]:
    if _SELECT_STAR.search(sql or ""):
        return False, "SELECT * is not allowed; project explicit columns"
    return True, ""


def is_single_statement(sql: str) -> Tuple[bool, str]:
    # Allow exactly one statement; tolerate a single trailing semicolon.
    stripped = (sql or "").strip().rstrip(";")
    if ";" in stripped:
        return False, "only a single statement is allowed"
    return True, ""


def validate(sql: str) -> Tuple[bool, str]:
    for check in (is_select_only, is_single_statement, no_select_star):
        ok, reason = check(sql)
        if not ok:
            return False, reason
    return True, ""
