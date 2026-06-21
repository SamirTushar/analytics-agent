"""ReviewStore — the test set + the domain expert's manual pass/fail + critique
labels. These labels are the ground truth the LLM judge is measured against
(precision/recall) and the few-shot critiques that seed it.
"""
from __future__ import annotations

from typing import List, Optional

from store import db


class ReviewStore:
    def __init__(self):
        self.con = db.connect()

    def cases(self) -> List[dict]:
        rows = self.con.execute(
            """SELECT c.id, c.dim, c.question, c.answer, l.verdict, l.critique
               FROM review_cases c LEFT JOIN manual_labels l ON l.case_id = c.id
               ORDER BY CAST(substr(c.id, 2) AS INTEGER)"""
        ).fetchall()
        return [
            {"id": r["id"], "dim": r["dim"], "q": r["question"], "ans": r["answer"],
             "label": r["verdict"], "critique": r["critique"] or ""}
            for r in rows
        ]

    def add_case(self, case_id: str, dim: str, question: str, answer: str) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO review_cases (id, dim, question, answer) VALUES (?, ?, ?, ?)",
            (case_id, dim, question, answer),
        )
        self.con.commit()

    def set_label(self, case_id: str, verdict: Optional[str], critique: str) -> None:
        self.con.execute(
            """INSERT INTO manual_labels (case_id, verdict, critique, updated_at)
               VALUES (?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(case_id) DO UPDATE SET
                 verdict=excluded.verdict, critique=excluded.critique,
                 updated_at=CURRENT_TIMESTAMP""",
            (case_id, verdict, critique),
        )
        self.con.commit()

    def labeled_count(self) -> int:
        return self.con.execute(
            "SELECT COUNT(*) FROM manual_labels WHERE verdict IS NOT NULL"
        ).fetchone()[0]

    def total(self) -> int:
        return self.con.execute("SELECT COUNT(*) FROM review_cases").fetchone()[0]
