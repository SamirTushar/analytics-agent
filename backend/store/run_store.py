"""Persist and fetch RunRecords. The full run-record JSON lives in payload_json
so the audit trail can be replayed into any tab without schema churn; indexed
columns (question, asof, created_at) support later error-analysis queries.
"""
from __future__ import annotations

import json
from typing import List, Optional

from agent.contracts import RunRecord
from store import db


class RunStore:
    def __init__(self):
        self.con = db.connect()

    def save(self, run: RunRecord) -> int:
        payload = run.to_payload()
        cur = self.con.execute(
            "INSERT INTO runs (question, asof, payload_json) VALUES (?, ?, ?)",
            (run.question, run.asOf, json.dumps(payload)),
        )
        self.con.commit()
        run_id = cur.lastrowid
        # stamp the assigned id back into the stored payload
        payload["id"] = run_id
        self.con.execute(
            "UPDATE runs SET payload_json=? WHERE id=?", (json.dumps(payload), run_id)
        )
        self.con.commit()
        return run_id

    def get(self, run_id: int) -> Optional[dict]:
        row = self.con.execute(
            "SELECT payload_json FROM runs WHERE id=?", (run_id,)
        ).fetchone()
        return json.loads(row["payload_json"]) if row else None

    def list(self, limit: int = 200) -> List[dict]:
        rows = self.con.execute(
            "SELECT payload_json, created_at FROM runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        out = []
        for r in rows:
            p = json.loads(r["payload_json"])
            p.setdefault("created_at", r["created_at"])  # for time-series aggregation
            out.append(p)
        return out

    def add_feedback(self, run_id: int, signal: str) -> None:
        self.con.execute(
            "INSERT INTO feedback (run_id, signal) VALUES (?, ?)", (run_id, signal)
        )
        self.con.commit()

    # ---- cockpit annotations (over logged runs) ----
    def set_annotation(self, run_id: int, verdict, note: str, failure_mode: str) -> None:
        self.con.execute(
            """INSERT INTO run_annotations (run_id, verdict, note, failure_mode, updated_at)
               VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(run_id) DO UPDATE SET
                 verdict=excluded.verdict, note=excluded.note,
                 failure_mode=excluded.failure_mode, updated_at=CURRENT_TIMESTAMP""",
            (run_id, verdict, note, failure_mode),
        )
        self.con.commit()

    def annotations(self) -> dict:
        rows = self.con.execute(
            "SELECT run_id, verdict, note, failure_mode FROM run_annotations").fetchall()
        return {r["run_id"]: {"verdict": r["verdict"], "note": r["note"],
                              "failure_mode": r["failure_mode"]} for r in rows}

    def get_annotation(self, run_id: int) -> Optional[dict]:
        return self.annotations().get(run_id)
