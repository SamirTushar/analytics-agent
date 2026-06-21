"""Judge alignment — measure the J0 Outcome judge against the domain expert's manual
labels. We report PRECISION and RECALL (not raw agreement, which misleads when the
classes are imbalanced), treating FAIL as the positive class (the actionable one:
did the judge catch the bad answers?). Iterate the judge prompt until it converges
with the human (Hamel hit >90% in ~3 rounds).

Run:  python -m evals.l2.alignment
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

if __name__ == "__main__" and __package__ is None:  # allow `python evals/l2/alignment.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evals.l2 import judges
from evals.manual.labels import ReviewStore
from store import db


def align() -> dict:
    store = ReviewStore()
    labeled = [c for c in store.cases() if c["label"] in ("PASS", "FAIL")]
    total = store.total()
    if not labeled:
        return {"precision": None, "recall": None, "n": 0, "total": total,
                "status": "not yet aligned — label the review set first"}

    tp = fp = fn = 0  # positive class = FAIL
    for c in labeled:
        jv = judges.outcome(c["q"], "(not available)", c["ans"])[0].verdict
        human = c["label"]
        if jv == "FAIL" and human == "FAIL":
            tp += 1
        elif jv == "FAIL" and human == "PASS":
            fp += 1
        elif jv == "PASS" and human == "FAIL":
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0

    con = db.connect()
    con.execute(
        "INSERT INTO alignment (precision, recall, n, total) VALUES (?, ?, ?, ?)",
        (precision, recall, len(labeled), total),
    )
    con.commit()
    return {"precision": round(precision, 2), "recall": round(recall, 2),
            "n": len(labeled), "total": total}


def evaluate(cases: List[dict], extra_fewshot: str = "") -> dict:
    """Precision/recall of J0 over the given labeled cases (FAIL = positive class),
    optionally with an extra few-shot example injected. Does NOT persist — used by the
    Eval Studio judge-alignment regression gate to compare baseline vs candidate."""
    labeled = [c for c in cases if c.get("verdict") in ("PASS", "FAIL")]
    tp = fp = fn = 0
    for c in labeled:
        jv = judges.outcome(c["question"], "(not available)", c["answer"], extra_fewshot=extra_fewshot)[0].verdict
        human = c["verdict"]
        if jv == "FAIL" and human == "FAIL":
            tp += 1
        elif jv == "FAIL" and human == "PASS":
            fp += 1
        elif jv == "PASS" and human == "FAIL":
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    return {"precision": round(precision, 3), "recall": round(recall, 3), "n": len(labeled)}


def disagreements() -> List[dict]:
    """Items where the judge's verdict differs from the expert's manual label — the
    actionable view behind a low precision/recall (eval-library / V2 §6)."""
    store = ReviewStore()
    out = []
    for c in store.cases():
        if c["label"] not in ("PASS", "FAIL"):
            continue
        jv = judges.outcome(c["q"], "(not available)", c["ans"])[0].verdict
        if jv != c["label"]:
            out.append({"id": c["id"], "dim": c["dim"], "q": c["q"], "ans": c["ans"],
                        "manual": c["label"], "judge": jv})
    return out


def latest() -> Optional[dict]:
    con = db.connect()
    row = con.execute(
        "SELECT precision, recall, n, total FROM alignment ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not row:
        return None
    return {"precision": row["precision"], "recall": row["recall"],
            "n": row["n"], "total": row["total"]}


if __name__ == "__main__":
    res = align()
    if res.get("precision") is None:
        print(res.get("status", "not yet aligned"))
    else:
        print(f"precision={res['precision']} recall={res['recall']} "
              f"(judge vs {res['n']} labeled, of {res['total']} in set)")
