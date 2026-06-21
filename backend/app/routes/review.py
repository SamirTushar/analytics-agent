"""Manual eval (critique shadowing) routes — the test set + the expert's labels.
GET /review returns the dimension-tagged cases with current labels and the judge
alignment summary (precision/recall arrive in Stage 7; until then it's null)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from evals.manual.labels import ReviewStore

router = APIRouter()
_store: Optional[ReviewStore] = None


def store() -> ReviewStore:
    global _store
    if _store is None:
        _store = ReviewStore()
    return _store


class LabelBody(BaseModel):
    verdict: Optional[str] = None
    critique: str = ""


@router.get("/review")
def get_review() -> dict:
    s = store()
    return {
        "cases": s.cases(),
        "align": {"precision": None, "recall": None,
                  "labeled": s.labeled_count(), "total": s.total()},
    }


@router.put("/review/{case_id}")
def put_review(case_id: str, body: LabelBody) -> dict:
    store().set_label(case_id, body.verdict, body.critique)
    return {"ok": True, "id": case_id}
