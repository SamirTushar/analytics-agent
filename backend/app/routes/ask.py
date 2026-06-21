"""POST /ask — run one turn through the agent pipeline and return the RunRecord."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from agent import pipeline
from app import deps

router = APIRouter()


class Turn(BaseModel):
    role: str
    content: str


class AskBody(BaseModel):
    question: str
    asOf: Optional[str] = None
    history: Optional[List[Turn]] = None


@router.post("/ask")
def ask(body: AskBody) -> dict:
    history = [t.model_dump() for t in body.history] if body.history else None
    run = pipeline.run_turn(
        body.question, as_of=body.asOf, db=deps.get_db(),
        history=history, person=deps.get_person(),
    )
    run_id = deps.get_runs().save(run)
    payload = run.to_payload()
    payload["id"] = run_id
    return payload
