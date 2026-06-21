"""Eval Studio persistence (splittable internal module — kept behind a clean seam so
it can be extracted behind an API later). Candidate annotations, the promoted library
(versioned + provenance), the held-out gold set, and the promotion log.
"""
from __future__ import annotations

import json
from typing import List, Optional

from store import db


class StudioStore:
    def __init__(self):
        self.con = db.connect()
        self._seed_gold()

    def _seed_gold(self) -> None:
        if self.con.execute("SELECT COUNT(*) FROM gold_set").fetchone()[0] > 0:
            return
        # held-out gold: a few known-verdict items the judge is calibrated against
        from evals.manual.review_set import REVIEW_SET
        for c in REVIEW_SET:
            if c.get("label") in ("PASS", "FAIL"):
                self.con.execute(
                    "INSERT OR IGNORE INTO gold_set (case_id, question, answer, verdict) VALUES (?, ?, ?, ?)",
                    (c["id"], c["q"], c["ans"], c["label"]),
                )
        self.con.commit()

    # ---- candidates ----
    def add_candidate(self, item_key, question, answer, dim, reviewer, verdict, critique) -> int:
        cur = self.con.execute(
            """INSERT INTO candidate_annotations
               (item_key, question, answer, dim, reviewer, verdict, critique)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (item_key, question, answer, dim, reviewer, verdict, critique),
        )
        self.con.commit()
        return cur.lastrowid

    def candidates(self, status: Optional[str] = None) -> List[dict]:
        if status:
            rows = self.con.execute(
                "SELECT * FROM candidate_annotations WHERE status=? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = self.con.execute(
                "SELECT * FROM candidate_annotations ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def get_candidate(self, cid: int) -> Optional[dict]:
        r = self.con.execute("SELECT * FROM candidate_annotations WHERE id=?", (cid,)).fetchone()
        return dict(r) if r else None

    def annotations_for(self, item_key: str) -> List[dict]:
        rows = self.con.execute(
            "SELECT * FROM candidate_annotations WHERE item_key=?", (item_key,)).fetchall()
        return [dict(r) for r in rows]

    def set_status(self, cid: int, status: str) -> None:
        self.con.execute("UPDATE candidate_annotations SET status=? WHERE id=?", (status, cid))
        self.con.commit()

    # ---- library ----
    def add_library_entry(self, annotation_id, question, answer, dim, verdict, critique, provenance) -> int:
        cur = self.con.execute(
            """INSERT INTO library_entries
               (annotation_id, question, answer, dim, verdict, critique, provenance_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (annotation_id, question, answer, dim, verdict, critique, json.dumps(provenance)),
        )
        self.con.commit()
        return cur.lastrowid

    def library(self, active_only: bool = False) -> List[dict]:
        q = "SELECT * FROM library_entries" + (" WHERE active=1" if active_only else "") + " ORDER BY id DESC"
        rows = self.con.execute(q).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["provenance"] = json.loads(d.pop("provenance_json") or "{}")
            out.append(d)
        return out

    def set_library_active(self, entry_id: int, active: bool) -> None:
        self.con.execute("UPDATE library_entries SET active=? WHERE id=?", (1 if active else 0, entry_id))
        self.con.commit()

    # ---- gold + log ----
    def gold(self) -> List[dict]:
        rows = self.con.execute("SELECT case_id, question, answer, verdict FROM gold_set").fetchall()
        return [dict(r) for r in rows]

    def log(self, annotation_id, action, gates, actor) -> None:
        self.con.execute(
            "INSERT INTO promotion_log (annotation_id, action, gates_json, actor) VALUES (?, ?, ?, ?)",
            (annotation_id, action, json.dumps(gates), actor),
        )
        self.con.commit()
