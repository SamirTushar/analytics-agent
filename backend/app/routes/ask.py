"""POST /ask — run one turn through the agent pipeline and return the RunRecord."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from agent import pipeline
from app import deps

router = APIRouter()


class AskBody(BaseModel):
    question: str
    asOf: Optional[str] = None


@router.post("/ask")
def ask(body: AskBody) -> dict:
    run = pipeline.run_turn(body.question, as_of=body.asOf, db=deps.get_db())
    run_id = deps.get_runs().save(run)
    payload = run.to_payload()
    payload["id"] = run_id
    return payload
