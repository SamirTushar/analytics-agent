"""Run history + error-analysis aggregation endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import deps
from evals import error_analysis

router = APIRouter()


@router.get("/runs/analysis")
def runs_analysis() -> dict:
    return error_analysis.analyze()


@router.get("/runs/{run_id}")
def get_run(run_id: int) -> dict:
    run = deps.get_runs().get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="run not found")
    return run
