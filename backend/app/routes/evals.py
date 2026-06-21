"""Evals catalog — the "see my evals" surface: every L1 assertion (plain-English)
and every judge (id + active prompt + version), so an expert can build a mental model
of what's being checked. Judge prompts are editable via /config/judge/{id}.
"""
from __future__ import annotations

from fastapi import APIRouter

from evals.l1.assertions import CATALOG
from evals.l2.judge_prompts import JUDGES
from store import config_store

router = APIRouter()


@router.get("/evals/catalog")
def catalog() -> dict:
    l1 = [{"category": c, "id": i, "description": d} for (c, i, d) in CATALOG]
    judges = []
    for j in JUDGES:
        entry = {"id": j["id"], "name": j["name"], "tag": j["tag"], "built": j["built"]}
        if j["built"]:
            v, content = config_store.get_active_judge(j["id"])
            entry["version"] = v
            entry["prompt"] = content
        judges.append(entry)
    return {"l1": l1, "l1_count": len(l1), "judges": judges}
