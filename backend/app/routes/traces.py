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


class MakeEvalBody(BaseModel):
    failure_mode: str
    verdict: str = "FAIL"
    critique: str = ""


@router.post("/traces/{run_id}/make-eval")
def make_eval(run_id: int, body: MakeEvalBody) -> dict:
    """The Guard station: from a tagged failure, (a) append the example to the
    regression test set and (b) scaffold a versioned judge for that failure mode —
    both write to the eval library the agent uses (judge is picked up by the runner)."""
    import re

    from evals.manual.labels import ReviewStore
    from store import config_store

    run = deps.get_runs().get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="trace not found")

    # (a) regression test set
    rs = ReviewStore()
    case_id = f"rg_{run_id}"
    rs.add_case(case_id, run.get("genDim") or "regression", run.get("question", ""),
                run.get("narrative", ""))
    rs.set_label(case_id, body.verdict, body.critique)

    # (b) scaffold a versioned judge for the failure mode (active → runs in the suite)
    slug = re.sub(r"[^a-z0-9]+", "_", body.failure_mode.lower()).strip("_") or "mode"
    judge_id = f"fm_{slug}"
    stub = (
        "You are a supply-chain analytics QA judge. Judge ONE thing: does the ANSWER "
        f"exhibit the '{body.failure_mode}' failure mode? Write a critique, then a binary "
        "verdict — FAIL if it exhibits the failure, otherwise PASS. No numeric scores."
    )
    version = config_store.save_judge(judge_id, stub, note=f"scaffolded from trace {run_id} ({body.failure_mode})")
    return {"ok": True, "case_id": case_id, "judge_id": judge_id, "judge_version": version}
