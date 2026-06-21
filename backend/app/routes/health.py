"""GET /health — quick liveness + config check for the demo."""
from __future__ import annotations

from fastapi import APIRouter

from app import config, deps

router = APIRouter()


@router.get("/health")
def health() -> dict:
    db = deps.get_db()
    return {
        "status": "ok",
        "model_agent": config.MODEL_AGENT,
        "model_judge": config.MODEL_JUDGE,
        "api_key_present": bool(config.ANTHROPIC_API_KEY),
        "token_budget": config.TOKEN_BUDGET,
        "tables": db.tables(),
        "orders_rows": db.row_count(),
    }
