"""POST /feedback — lightweight production 👍/👎 on an answer. This is production
signal (it flags answers to pull into the test set), NOT critique shadowing."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app import deps

router = APIRouter()


class FeedbackBody(BaseModel):
    run_id: int
    signal: str  # "up" | "down"


@router.post("/feedback")
def feedback(body: FeedbackBody) -> dict:
    deps.get_runs().add_feedback(body.run_id, body.signal)
    return {"ok": True}
