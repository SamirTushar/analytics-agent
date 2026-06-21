"""Context Assembler (deterministic-first). Gathers candidate blocks, fits them to
the token budget, and emits a manifest where every block carries
{name, tokens, included, reason_if_excluded}. It also returns the *included*
components so the pipeline sends exactly what the manifest shows — the Context tab
is then a faithful view of what reached the model, not a sanitized summary.

Core blocks (system, schema) are never dropped. Lower-priority blocks (few-shot,
history, semantic, org) are dropped if the running total would exceed the budget,
each marked excluded with reason "budget".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from agent.contracts import Block, ContextManifest
from context import blocks as B
from memory.org_reference import ORG_FACTS


@dataclass
class Assembled:
    manifest: ContextManifest
    schema_text: str
    semantic: List[str] = field(default_factory=list)
    org: List[str] = field(default_factory=list)
    person: List[str] = field(default_factory=list)
    history: Optional[str] = None
    fewshot: bool = False


def assemble(
    schema_text: str,
    semantic_defs: Optional[List[str]] = None,
    org_facts: Optional[List[str]] = None,
    person_facts: Optional[List[str]] = None,
    history: Optional[str] = None,
    budget: int = 8000,
) -> Assembled:
    semantic_defs = semantic_defs or []
    org_facts = org_facts if org_facts is not None else ORG_FACTS
    person_facts = person_facts or []

    system = B.system_block()                 # core
    schema = B.schema_block(schema_text)      # core
    semantic = B.semantic_block(semantic_defs)
    person = B.person_block(person_facts)
    org = B.org_block(org_facts)
    hist = B.history_block(history)
    fewshot = B.fewshot_block()
    longterm = B.longterm_candidates_block()

    # Greedy budget fit. Core first; then priority order for the optional blocks.
    used = system.tokens + schema.tokens
    optional = [person, org, semantic, hist, fewshot]  # highest → lowest priority
    for blk in optional:
        if not blk.included:
            continue
        if used + blk.tokens <= budget:
            used += blk.tokens
        else:
            blk.included = False
            blk.reason = "budget"
            blk.text = None

    # Manifest order mirrors design-reference.jsx (Person after semantic).
    ordered = [system, semantic, person, org, hist, schema, fewshot, longterm]
    manifest = ContextManifest(limit=budget, used=used, blocks=ordered)

    return Assembled(
        manifest=manifest,
        schema_text=schema_text,
        semantic=semantic_defs if semantic.included else [],
        org=org_facts if org.included else [],
        person=person_facts if person.included else [],
        history=history if hist.included and history else None,
        fewshot=fewshot.included,
    )
