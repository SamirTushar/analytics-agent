"""Writable memory = exactly two stores: Chat and Person.

- Chat: the conversation, built turn by turn. It lives with the request (the client
  sends recent turns); `format_history` renders it for the context window.
- Person: what the agent learns about how THIS user likes answers. Persisted in
  SQLite across sessions; the Memory Curator writes/updates/evicts it.

Org is NOT here — it is read-only reference (see org_reference.py).
"""
from __future__ import annotations

from typing import Dict, List, Optional

from store import db


class PersonStore:
    def __init__(self):
        self.con = db.connect()
        self._seed()

    def _seed(self) -> None:
        n = self.con.execute("SELECT COUNT(*) FROM person_memory").fetchone()[0]
        if n == 0:
            for text in db.PERSON_SEED:
                self.con.execute(
                    "INSERT OR IGNORE INTO person_memory (text, confidence) VALUES (?, 0.9)", (text,)
                )
            self.con.commit()

    def facts(self) -> List[str]:
        rows = self.con.execute(
            "SELECT text FROM person_memory WHERE status='active' ORDER BY id"
        ).fetchall()
        return [r["text"] for r in rows]

    def add(self, text: str) -> None:
        self.con.execute(
            "INSERT OR IGNORE INTO person_memory (text, confidence) VALUES (?, 0.6)", (text,)
        )
        self.con.commit()

    def update(self, old_text: str, new_text: str) -> None:
        self.con.execute(
            "UPDATE person_memory SET text=?, updated_at=CURRENT_TIMESTAMP WHERE text=?",
            (new_text, old_text),
        )
        self.con.commit()

    def evict(self, text: str) -> None:
        self.con.execute(
            "UPDATE person_memory SET status='evicted', updated_at=CURRENT_TIMESTAMP WHERE text=?",
            (text,),
        )
        self.con.commit()


def format_history(history: Optional[List[Dict[str, str]]], max_turns: int = 6) -> Optional[str]:
    """Render recent chat turns for the conversation-history context block."""
    if not history:
        return None
    recent = history[-max_turns:]
    lines = []
    for m in recent:
        who = "You" if m.get("role") == "user" else "Agent"
        text = (m.get("content") or "").strip().replace("\n", " ")
        if text:
            lines.append(f"{who}: {text[:200]}")
    return "\n".join(lines) if lines else None
