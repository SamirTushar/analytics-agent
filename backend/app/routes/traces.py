"""The cockpit's data API — logged runs (traces) with search/filter, a one-screen
detail, and the expert's open-coding labels (pass/fail + note + failure-mode tag).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import deps

router = APIRouter()


def _slim(r: dict, ann: dict) -> dict:
    a = ann.get(r.get("id"), {})
    return {
        "id": r.get("id"),
        "question": r.get("question", ""),
        "genDim": r.get("genDim", ""),
        "genTag": r.get("genTag", ""),
        "depth": r.get("depth", ""),
        "masked": r.get("masked", False),
        "mode": r.get("mode", "answer"),
        "cost": r.get("cost", 0.0),
        "latencyMs": r.get("latencyMs", 0),
        "outcome": (r.get("outcomeV") or {}).get("verdict", ""),
        "fit": (r.get("fitV") or {}).get("verdict", ""),
        "label": a.get("verdict"),
        "failure_mode": a.get("failure_mode", ""),
        "has_note": bool(a.get("note")),
    }


@router.get("/traces")
def list_traces(dim: Optional[str] = None, verdict: Optional[str] = None,
                labeled: Optional[str] = None, q: Optional[str] = None,
                limit: int = 500) -> dict:
    store = deps.get_runs()
    ann = store.annotations()
    allrows = [_slim(r, ann) for r in store.list(limit=limit)]
    dims = sorted({x["genDim"] for x in allrows if x["genDim"]})
    rows = allrows
    if dim:
        rows = [x for x in rows if x["genDim"] == dim]
    if verdict:
        rows = [x for x in rows if x["outcome"] == verdict]
    if labeled == "1":
        rows = [x for x in rows if x["label"]]
    elif labeled == "0":
        rows = [x for x in rows if not x["label"]]
    if q:
        ql = q.lower()
        rows = [x for x in rows if ql in x["question"].lower()]
    return {"traces": rows, "count": len(rows), "dims": dims}


@router.get("/traces/error-analysis")
def error_analysis_tags() -> dict:
    from evals import error_analysis
    return error_analysis.tags()


@router.get("/traces/{run_id}")
def get_trace(run_id: int) -> dict:
    store = deps.get_runs()
    run = store.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="trace not found")
    run["annotation"] = store.get_annotation(run_id) or {}
    return run


class LabelBody(BaseModel):
    verdict: Optional[str] = None
    note: str = ""
    failure_mode: str = ""


@router.put("/traces/{run_id}/label")
def label_trace(run_id: int, body: LabelBody) -> dict:
    deps.get_runs().set_annotation(run_id, body.verdict, body.note, body.failure_mode)
    return {"ok": True, "id": run_id}
