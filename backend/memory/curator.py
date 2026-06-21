"""Memory Curator — an LLM subagent. After a turn it decides what to write / update /
evict in Person memory and emits a structured delta (each change with a reason).
Eviction reasons are explicit (superseded, low confidence, etc.). It does not touch
Chat (the conversation is the Chat store) or Org (read-only).
"""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field

from agent import llm
from agent.contracts import MemoryDelta
from memory.stores import PersonStore

_SYS = (
    "You curate long-term memory about how THIS user likes analytics answers — their "
    "role, preferred depth, the metrics/targets they track, and how they like results "
    "framed. You never store the data itself, only durable preferences."
)


class _Delta(BaseModel):
    verb: str = Field(description="one of: added, updated, evicted")
    text: str = Field(description="the Person-memory item")
    reason: str = Field(description="why, e.g. 'observed this turn', 'superseded by newer preference'")


class _CuratorOut(BaseModel):
    deltas: List[_Delta] = Field(default_factory=list)
    learned: str = Field(default="", description="one short line summarizing what was learned this turn")


def curate(question: str, narrative: str, depth: str, person_facts: List[str],
           store: PersonStore, model: str = None) -> tuple:
    """Returns (memory_delta, learned, input_tokens, output_tokens). Applies changes to the store."""
    user = (
        f"Current Person memory:\n" + ("\n".join(f"- {p}" for p in person_facts) or "(empty)") + "\n\n"
        f"This turn —\nQuestion: {question}\nChosen depth: {depth}\nAnswer: {narrative[:600]}\n\n"
        "Decide at most TWO durable updates to Person memory (add/update/evict). Prefer no change "
        "if nothing durable was revealed. Do not store the specific figures. Return JSON with "
        "`deltas` (each {verb, text, reason}) and a one-line `learned`."
    )
    try:
        out, it, ot = llm.structured(_SYS, user, _CuratorOut, model=model, max_tokens=400)
    except Exception:
        return [], "", 0, 0

    applied: List[MemoryDelta] = []
    for d in out.deltas:
        verb = (d.verb or "").lower().strip()
        if verb == "added" and d.text:
            store.add(d.text)
        elif verb == "updated" and d.text:
            # text may be "old → new"; store the new phrasing
            new = d.text.split("→")[-1].strip().strip('"')
            store.add(new)
        elif verb == "evicted" and d.text:
            store.evict(d.text.strip().strip('"'))
        else:
            continue
        applied.append(MemoryDelta(verb=verb, memory="Person", text=d.text, reason=d.reason or ""))
    return applied, (out.learned or "").strip(), it, ot
