"""Seed the review test set + initial expert labels into SQLite. Idempotent.

Run:  python scripts/seed_review_set.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evals.manual.review_set import REVIEW_SET  # noqa: E402
from store import db  # noqa: E402


def main() -> None:
    con = db.connect()
    for c in REVIEW_SET:
        con.execute(
            "INSERT OR REPLACE INTO review_cases (id, dim, question, answer) VALUES (?, ?, ?, ?)",
            (c["id"], c["dim"], c["q"], c["ans"]),
        )
        if c.get("label"):
            con.execute(
                """INSERT INTO manual_labels (case_id, verdict, critique)
                   VALUES (?, ?, ?)
                   ON CONFLICT(case_id) DO UPDATE SET verdict=excluded.verdict,
                     critique=excluded.critique""",
                (c["id"], c["label"], c.get("critique", "")),
            )
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM review_cases").fetchone()[0]
    labeled = con.execute("SELECT COUNT(*) FROM manual_labels WHERE verdict IS NOT NULL").fetchone()[0]
    print(f"seeded {n} review cases, {labeled} pre-labeled")


if __name__ == "__main__":
    main()
