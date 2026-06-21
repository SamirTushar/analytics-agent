"""The review queue — prioritized so expert time goes where it matters (design §3):
production 👎 → judge↔production disagreement → low-confidence/N-A → uncovered-dim →
random sample. Reads the shared store (run records, feedback, review labels); the chat
WRITES these, Eval Studio READS them.
"""
from __future__ import annotations

import random
from typing import List

from evals.l2 import alignment
from store import db
from store.run_store import RunStore


def _qtype(q: str) -> str:
    s = (q or "").lower()
    if "trend" in s:
        return "trend"
    if " vs " in s or "compare" in s:
        return "comparison"
    if any(k in s for k in ("top", "most", "least", "highest", "lowest", " by ")):
        return "ranking"
    return "single-lookup"


def build(limit: int = 20) -> List[dict]:
    runs = RunStore().list(limit=2000)
    by_id = {r.get("id"): r for r in runs}
    con = db.connect()
    downs = [row["run_id"] for row in con.execute(
        "SELECT DISTINCT run_id FROM feedback WHERE signal='down'").fetchall()]

    items: List[dict] = []
    seen = set()

    def add(key, question, answer, dim, judge, priority, reason):
        if key in seen:
            return
        seen.add(key)
        items.append({"key": key, "question": question, "answer": answer, "dim": dim,
                      "judge": judge, "priority": priority, "reason": reason})

    # 1) production 👎
    for rid in downs:
        r = by_id.get(rid)
        if r:
            add(f"run:{rid}", r.get("question", ""), r.get("narrative", ""),
                _qtype(r.get("question", "")), (r.get("outcomeV") or {}).get("verdict", ""),
                1, "production 👎")

    # 2) judge ↔ label disagreement (review set)
    for d in alignment.disagreements():
        add(f"case:{d['id']}", d["q"], d["ans"], d["dim"], d["judge"], 2,
            f"judge↔label disagreement (you {d['manual']} / judge {d['judge']})")

    # 3) low-confidence / judge not applicable (N/A outcome)
    for r in runs:
        if (r.get("outcomeV") or {}).get("verdict") == "N/A":
            add(f"run:{r.get('id')}", r.get("question", ""), r.get("narrative", ""),
                _qtype(r.get("question", "")), "N/A", 3, "judge not applicable / low-confidence")

    # 4) random sample of the rest
    rest = [r for r in runs if f"run:{r.get('id')}" not in seen]
    for r in random.sample(rest, min(5, len(rest))):
        add(f"run:{r.get('id')}", r.get("question", ""), r.get("narrative", ""),
            _qtype(r.get("question", "")), (r.get("outcomeV") or {}).get("verdict", ""),
            4, "random sample")

    items.sort(key=lambda x: x["priority"])
    return items[:limit]
