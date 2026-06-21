"""Versioned, editable config — the backing store for the V2 control surfaces
(prompt editor, semantic editor, judge-prompt editing). One active version per asset;
every save creates a new active version (the prior stays for rollback). Seeded from
the code constants on first run so behavior is unchanged until someone edits.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from store import db

_SEMANTIC_YAML = Path(__file__).resolve().parents[1] / "semantic" / "semantic.yaml"


def _con():
    return db.connect()


def _seed() -> None:
    con = _con()
    if con.execute("SELECT COUNT(*) FROM prompt_versions").fetchone()[0] == 0:
        from agent.prompts import SYS_INSTR
        con.execute("INSERT INTO prompt_versions (content, active, note) VALUES (?, 1, ?)",
                    (SYS_INSTR, "seed"))
    if con.execute("SELECT COUNT(*) FROM semantic_versions").fetchone()[0] == 0:
        try:
            yaml_text = _SEMANTIC_YAML.read_text()
        except Exception:
            yaml_text = ""
        con.execute("INSERT INTO semantic_versions (content, active, note) VALUES (?, 1, ?)",
                    (yaml_text, "seed"))
    if con.execute("SELECT COUNT(*) FROM judge_prompt_versions").fetchone()[0] == 0:
        from evals.l2.judge_prompts import OUTCOME_SYS, FIT_SYS
        for jid, content in (("outcome", OUTCOME_SYS), ("fit", FIT_SYS)):
            con.execute(
                "INSERT INTO judge_prompt_versions (judge_id, content, active, note) VALUES (?, ?, 1, ?)",
                (jid, content, "seed"))
    con.commit()


# ---- generic helpers over a (table, optional judge_id) ----

def _get_active(table: str, judge_id: Optional[str] = None) -> Tuple[int, str]:
    _seed()
    con = _con()
    if judge_id is not None:
        row = con.execute(
            f"SELECT id, content FROM {table} WHERE judge_id=? AND active=1 ORDER BY id DESC LIMIT 1",
            (judge_id,)).fetchone()
    else:
        row = con.execute(
            f"SELECT id, content FROM {table} WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
    return (row["id"], row["content"]) if row else (0, "")


def _save(table: str, content: str, note: str, judge_id: Optional[str] = None) -> int:
    _seed()
    con = _con()
    if judge_id is not None:
        con.execute(f"UPDATE {table} SET active=0 WHERE judge_id=?", (judge_id,))
        cur = con.execute(
            f"INSERT INTO {table} (judge_id, content, active, note) VALUES (?, ?, 1, ?)",
            (judge_id, content, note))
    else:
        con.execute(f"UPDATE {table} SET active=0")
        cur = con.execute(f"INSERT INTO {table} (content, active, note) VALUES (?, 1, ?)",
                          (content, note))
    con.commit()
    return cur.lastrowid


def _versions(table: str, judge_id: Optional[str] = None) -> List[dict]:
    _seed()
    con = _con()
    where = "WHERE judge_id=?" if judge_id is not None else ""
    args = (judge_id,) if judge_id is not None else ()
    rows = con.execute(
        f"SELECT id, active, note, created_at FROM {table} {where} ORDER BY id DESC", args).fetchall()
    return [{"version": r["id"], "active": bool(r["active"]), "note": r["note"],
             "created_at": r["created_at"]} for r in rows]


def _rollback(table: str, version: int, judge_id: Optional[str] = None) -> None:
    con = _con()
    if judge_id is not None:
        con.execute(f"UPDATE {table} SET active=0 WHERE judge_id=?", (judge_id,))
        con.execute(f"UPDATE {table} SET active=1 WHERE id=? AND judge_id=?", (version, judge_id))
    else:
        con.execute(f"UPDATE {table} SET active=0")
        con.execute(f"UPDATE {table} SET active=1 WHERE id=?", (version,))
    con.commit()


# ---- prompt ----
def get_active_prompt() -> Tuple[int, str]:
    return _get_active("prompt_versions")

def save_prompt(content: str, note: str = "") -> int:
    return _save("prompt_versions", content, note)

def prompt_versions() -> List[dict]:
    return _versions("prompt_versions")

def rollback_prompt(version: int) -> None:
    _rollback("prompt_versions", version)


# ---- semantic ----
def get_active_semantic() -> Tuple[int, str]:
    return _get_active("semantic_versions")

def save_semantic(content: str, note: str = "") -> int:
    return _save("semantic_versions", content, note)

def semantic_versions() -> List[dict]:
    return _versions("semantic_versions")

def rollback_semantic(version: int) -> None:
    _rollback("semantic_versions", version)


# ---- judge prompts ----
def get_active_judge(judge_id: str) -> Tuple[int, str]:
    return _get_active("judge_prompt_versions", judge_id)

def save_judge(judge_id: str, content: str, note: str = "") -> int:
    return _save("judge_prompt_versions", content, note, judge_id)

def judge_versions(judge_id: str) -> List[dict]:
    return _versions("judge_prompt_versions", judge_id)

def rollback_judge(judge_id: str, version: int) -> None:
    _rollback("judge_prompt_versions", version, judge_id)


def active_judge_ids() -> List[str]:
    """Judge ids with an active prompt version — the runnable judge suite. A judge runs
    iff it has an active prompt, so scaffolding one (M4) or seeding J1/J4/J5 (M5) wires
    it straight into the pipeline."""
    _seed()
    rows = _con().execute(
        "SELECT DISTINCT judge_id FROM judge_prompt_versions WHERE active=1").fetchall()
    return [r["judge_id"] for r in rows]
