"""Error analysis — failure rate by dimension (build-out §4 stage 8). Aggregates the
Outcome-judge verdicts across stored runs, bucketed by the dimensions that fit this
agent: metric × question-type × time-window × data-shape. Also rolls up the manual
review set by its dimension tag. This is what tells you not just THAT it fails but
WHERE — the input to deciding which specialized judge to build next.
"""
from __future__ import annotations

import re
from typing import Dict, List

from evals.manual.labels import ReviewStore
from store.run_store import RunStore

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _metric_of(q: str) -> str:
    s = q.lower()
    if "margin" in s:
        return "margin"
    if "profit" in s:
        return "profit"
    if "order" in s or "late" in s or "count" in s:
        return "orders"
    return "sales"


def _qtype_of(q: str) -> str:
    s = q.lower()
    if any(k in s for k in ("trend", "over time", "by month", "monthly")):
        return "trend"
    if any(k in s for k in (" vs ", "versus", "compare")):
        return "comparison"
    if " and " in s:
        return "multi-part"
    if any(k in s for k in ("top", "most", "least", "highest", "lowest", "rank", " by ")):
        return "ranking"
    return "single-lookup"


def _window_of(q: str) -> str:
    s = q.lower()
    if "quarter" in s or re.search(r"\bq[1-4]\b", s):
        return "quarter"
    if _DATE.search(q) or "as of" in s:
        return "as-of"
    return "full-history"


def _shape_of(run: dict) -> str:
    n = len(run.get("result") or [])
    return "empty" if n == 0 else "single" if n == 1 else "multiple"


def _rate(rows: List[tuple]) -> Dict[str, dict]:
    """rows = list of (bucket, verdict). Returns {bucket: {fail_rate, n, fails}}."""
    agg: Dict[str, List[str]] = {}
    for bucket, verdict in rows:
        if verdict not in ("PASS", "FAIL"):
            continue
        agg.setdefault(bucket, []).append(verdict)
    out = {}
    for bucket, verdicts in agg.items():
        fails = sum(1 for v in verdicts if v == "FAIL")
        out[bucket] = {"fail_rate": round(fails / len(verdicts), 3), "n": len(verdicts), "fails": fails}
    return out


def tags() -> dict:
    """Failure-mode tag breakdown over the cockpit's open-coded labels (the human
    Find-the-pattern + Count station): count + failure-rate per mode, sorted by
    frequency. Distinct from analyze() (which buckets judge verdicts by dimension)."""
    from collections import Counter

    from store.run_store import RunStore
    ann = RunStore().annotations()
    labeled = [a for a in ann.values() if a.get("verdict")]
    total = len(labeled)
    modes = Counter((a.get("failure_mode") or "untagged")
                    for a in labeled if a.get("verdict") == "FAIL")
    out = [{"mode": m, "count": c, "rate": round(c / total, 3) if total else 0.0}
           for m, c in modes.most_common()]
    return {"modes": out, "labeled": total, "fails": sum(modes.values())}


def analyze() -> dict:
    runs = RunStore().list(limit=1000)
    by_metric, by_qtype, by_window, by_shape = [], [], [], []
    judged = 0
    for r in runs:
        verdict = (r.get("outcomeV") or {}).get("verdict")
        if verdict not in ("PASS", "FAIL"):
            continue
        judged += 1
        q = r.get("question", "")
        by_metric.append((_metric_of(q), verdict))
        by_qtype.append((_qtype_of(q), verdict))
        by_window.append((_window_of(q), verdict))
        by_shape.append((_shape_of(r), verdict))

    # manual review set rolled up by its own dimension tag
    review = [(c["dim"], c["label"]) for c in ReviewStore().cases() if c["label"] in ("PASS", "FAIL")]

    return {
        "runs_judged": judged,
        "failure_rate_by_dimension": {
            "metric": _rate(by_metric),
            "question_type": _rate(by_qtype),
            "time_window": _rate(by_window),
            "data_shape": _rate(by_shape),
        },
        "review_set_by_dimension": _rate(review),
    }
