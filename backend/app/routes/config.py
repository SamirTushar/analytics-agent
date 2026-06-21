"""V2 control surfaces — read/edit the versioned config (system prompt, semantic
layer, judge prompts). Every PUT creates a new active version; the prior stays for
rollback. The frontend pencils call these, then re-run the current question.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from store import config_store

router = APIRouter()


class ConfigBody(BaseModel):
    content: str
    note: str = ""


# ---- system prompt ----
@router.get("/config/prompt")
def get_prompt() -> dict:
    v, content = config_store.get_active_prompt()
    return {"version": v, "content": content, "versions": config_store.prompt_versions()}


@router.put("/config/prompt")
def put_prompt(body: ConfigBody) -> dict:
    v = config_store.save_prompt(body.content, body.note)
    return {"ok": True, "version": v}


@router.post("/config/prompt/rollback/{version}")
def rollback_prompt(version: int) -> dict:
    config_store.rollback_prompt(version)
    return {"ok": True, "version": version}


# ---- semantic layer ----
@router.get("/config/semantic")
def get_semantic() -> dict:
    v, content = config_store.get_active_semantic()
    return {"version": v, "content": content, "versions": config_store.semantic_versions()}


@router.put("/config/semantic")
def put_semantic(body: ConfigBody) -> dict:
    import yaml  # validate before saving so a bad edit can't break the pipeline
    try:
        yaml.safe_load(body.content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"invalid YAML: {e}")
    v = config_store.save_semantic(body.content, body.note)
    return {"ok": True, "version": v}


@router.post("/config/semantic/rollback/{version}")
def rollback_semantic(version: int) -> dict:
    config_store.rollback_semantic(version)
    return {"ok": True, "version": version}


# ---- judge prompts ----
@router.get("/config/judge/{judge_id}")
def get_judge(judge_id: str) -> dict:
    v, content = config_store.get_active_judge(judge_id)
    return {"version": v, "content": content, "versions": config_store.judge_versions(judge_id)}


@router.put("/config/judge/{judge_id}")
def put_judge(judge_id: str, body: ConfigBody) -> dict:
    v = config_store.save_judge(judge_id, body.content, body.note)
    return {"ok": True, "version": v}


@router.post("/config/judge/{judge_id}/rollback/{version}")
def rollback_judge(judge_id: str, version: int) -> dict:
    config_store.rollback_judge(judge_id, version)
    return {"ok": True, "version": version}
