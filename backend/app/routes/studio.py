"""Eval Studio routes — role-gated (X-Role header; not real auth — a demo gate).
Experts review the prioritized queue and submit candidate annotations; the principal
expert promotes through the gates. Promotion is reversible and logged with provenance,
and flows back into the product by hardening the Outcome judge's few-shot.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from evals.l2 import judge_prompts
from evalstudio import gates as gate_mod
from evalstudio import queue as queue_mod
from evalstudio.store import StudioStore
from store import config_store

router = APIRouter()
_store: Optional[StudioStore] = None


def store() -> StudioStore:
    global _store
    if _store is None:
        _store = StudioStore()
    return _store


def require_expert(x_role: str = Header(default="customer")) -> str:
    if x_role not in ("expert", "principal"):
        raise HTTPException(status_code=403, detail="Eval Studio requires an expert role")
    return x_role


def require_principal(x_role: str = Header(default="customer")) -> str:
    if x_role != "principal":
        raise HTTPException(status_code=403, detail="Promotion requires the principal-expert role")
    return x_role


class AnnotateBody(BaseModel):
    item_key: str
    question: str
    answer: str
    dim: str = ""
    verdict: str
    critique: str = ""
    reviewer: str = "reviewer"


@router.get("/studio/queue")
def get_queue(_: str = Depends(require_expert)) -> dict:
    return {"items": queue_mod.build()}


@router.get("/studio/candidates")
def get_candidates(_: str = Depends(require_expert)) -> dict:
    return {"candidates": store().candidates()}


@router.post("/studio/annotate")
def annotate(body: AnnotateBody, _: str = Depends(require_expert)) -> dict:
    cid = store().add_candidate(body.item_key, body.question, body.answer, body.dim,
                                body.reviewer, body.verdict, body.critique)
    # inter-annotator agreement signal (≥2 reviewers on the same item)
    anns = store().annotations_for(body.item_key)
    verdicts = {a["verdict"] for a in anns}
    iaa = {"reviewers": len(anns), "agree": len(verdicts) <= 1}
    return {"ok": True, "annotation_id": cid, "inter_annotator": iaa}


@router.get("/studio/library")
def get_library(_: str = Depends(require_expert)) -> dict:
    return {"entries": store().library()}


@router.post("/studio/promote/{annotation_id}")
def promote(annotation_id: int, role: str = Depends(require_principal)) -> dict:
    s = store()
    cand = s.get_candidate(annotation_id)
    if not cand:
        raise HTTPException(status_code=404, detail="candidate not found")
    result = gate_mod.run_gates(cand, s.library(active_only=True), s.gold(), is_principal=True)

    if not result["ok"]:
        s.set_status(annotation_id, "rejected")
        s.log(annotation_id, "rejected", result["gates"], role)
        return {"ok": False, "promoted": False, "gates": result["gates"]}

    # promote → library entry (provenance) + flow back into the Outcome judge few-shot
    provenance = {"annotation_id": annotation_id, "reviewer": cand["reviewer"],
                  "approved_by": role, "gates": {k: v["pass"] for k, v in result["gates"].items()}}
    entry_id = s.add_library_entry(annotation_id, cand["question"], cand["answer"],
                                   cand["dim"], cand["verdict"], cand["critique"], provenance)
    s.set_status(annotation_id, "promoted")
    s.log(annotation_id, "promoted", result["gates"], role)

    _, current = config_store.get_active_judge("outcome")
    fewshot = (f"\n\nQ: {cand['question']}\nA: {cand['answer']}\n"
               f"CRITIQUE: {cand['critique']}\nVERDICT: {cand['verdict']}")
    config_store.save_judge("outcome", current + fewshot, note=f"flow-back from annotation {annotation_id}")

    return {"ok": True, "promoted": True, "library_entry": entry_id, "gates": result["gates"]}


@router.post("/studio/library/{entry_id}/rollback")
def rollback(entry_id: int, role: str = Depends(require_principal)) -> dict:
    store().set_library_active(entry_id, False)
    store().log(0, "rolled_back", {"entry_id": entry_id}, role)
    return {"ok": True, "entry_id": entry_id}
