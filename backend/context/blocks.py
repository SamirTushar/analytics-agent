"""Builders for each context block + the org reference facts.

Org knowledge is READ-ONLY reference injected as context (build-out-plan §2): the
fiscal calendar, metric definitions, currency, the PII rule. A user's question can
never change it — it surfaces in the Context tab with a read-only marker. Stage 5
formalizes a read-only OrgStore; the assembler imports from there once it exists.
"""
from __future__ import annotations

from typing import List, Optional

from agent import prompts
from agent.contracts import Block
from context import tokens
from memory.org_reference import ORG_FACTS  # read-only org reference


def system_block() -> Block:
    t = prompts.SYS_INSTR
    return Block(name="System instructions", tokens=tokens.estimate(t), included=True, text=t)


def semantic_block(defs: List[str]) -> Block:
    if not defs:
        return Block(name="Semantic definitions (0)", tokens=0, included=False,
                     reason="no semantic terms matched this question")
    t = "\n".join(defs)
    return Block(name=f"Semantic definitions ({len(defs)})", tokens=tokens.estimate(t),
                 included=True, text=t)


def person_block(facts: List[str]) -> Block:
    if not facts:
        return Block(name="Person memory (0)", tokens=0, included=False,
                     reason="nothing learned about this user yet")
    t = "\n".join(facts)
    return Block(name=f"Person memory ({len(facts)})", tokens=tokens.estimate(t),
                 included=True, text=t)


def org_block(facts: List[str]) -> Block:
    t = "\n".join(facts)
    return Block(name=f"Org context · read-only ({len(facts)})", tokens=tokens.estimate(t),
                 included=True, org=True, text=t)


def history_block(history: Optional[str]) -> Block:
    if not history:
        return Block(name="Conversation history", tokens=0, included=True,
                     text="(first turn — no prior context)")
    return Block(name="Conversation history", tokens=tokens.estimate(history),
                 included=True, text=history)


def schema_block(schema_text: str) -> Block:
    return Block(name="Retrieved schema (orders)", tokens=tokens.estimate(schema_text),
                 included=True, text=schema_text)


def fewshot_block() -> Block:
    t = prompts.FEWSHOT
    return Block(name="Few-shot exemplars (2)", tokens=tokens.estimate(t), included=True, text=t)


def longterm_candidates_block(n: int = 4) -> Block:
    # Dumb-first: long-term retrieval isn't wired yet, so candidates sit below the
    # relevance threshold and are excluded. Stage 5+ promotes a saved-pairs retriever.
    return Block(name=f"Long-term memory candidates ({n})", tokens=0, included=False,
                 reason="below relevance threshold")
