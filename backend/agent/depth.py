"""Response-depth calibration. The agent picks concise / standard / deep itself
(the spec says "do not ask"). v1 is a transparent heuristic prior; a later stage
can let the model override it. Returns (depth, rationale) — both surface in the UI
(the Evals "Response calibration" card and the depth badge).
"""
from __future__ import annotations

from typing import Tuple

_DEEP = ("trend", "over time", "by month", "monthly", "year over", "quarter over", " forecast")
_STANDARD = ("compare", " vs ", "versus", "target", "most ", "least ", "highest", "lowest", "why", "driver")


def choose_depth(question: str) -> Tuple[str, str]:
    q = f" {question.lower().strip()} "
    if any(k in q for k in _DEEP) or _is_multipart(q):
        return (
            "deep",
            "A trend or multi-part question benefits from a driver and a caveat, so deep depth fits.",
        )
    if any(k in q for k in _STANDARD):
        return (
            "standard",
            "A comparison or target-referenced question benefits from brief framing, so standard depth fits.",
        )
    return (
        "concise",
        "A single-metric lookup or ranking is a direct question, so a concise answer is the right depth.",
    )


def _is_multipart(q: str) -> bool:
    # "top category and its biggest market" style — two asks joined by "and".
    return " and " in q and "?" not in q[:3] and len(q.split()) > 6
