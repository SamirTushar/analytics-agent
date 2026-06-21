"""Pydantic models. The RunRecord is the single object persisted per turn and
returned by POST /ask — it powers every tab in the UI. Field names and JSON keys
match what design-reference.jsx consumes (e.g. assertions use the JSON key "pass",
trace `kind` is one of root|chat|tool|judge|util, verdicts are "PASS"|"FAIL").
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ResultRow(BaseModel):
    label: str
    value: float


class Block(BaseModel):
    name: str
    tokens: int
    included: bool
    text: Optional[str] = None
    org: Optional[bool] = None
    reason: Optional[str] = None


class ContextManifest(BaseModel):
    limit: int
    used: int
    blocks: List[Block] = Field(default_factory=list)


class MemoryDelta(BaseModel):
    verb: str  # added | updated | evicted
    memory: str  # Person | Chat
    text: str
    reason: str


class Assertion(BaseModel):
    # The UI reads `a.pass`; "pass" is a Python keyword, so store as `passed`
    # and serialize under the alias "pass".
    model_config = ConfigDict(populate_by_name=True)
    id: str
    label: str
    passed: bool = Field(serialization_alias="pass")


class JudgeVerdict(BaseModel):
    verdict: str  # PASS | FAIL | N/A
    critique: str


class NamedVerdict(BaseModel):
    """A specialized judge's verdict carried in RunRecord.judges[] (the generic,
    config-driven judges beyond outcome/fit)."""
    id: str
    name: str = ""
    tag: str = ""
    verdict: str
    critique: str = ""


class Span(BaseModel):
    name: str
    start: int  # ms offset from invoke_agent start
    ms: int
    kind: str  # root | chat | tool | judge | util
    toks: int = 0
    cost: float = 0.0   # USD for this span
    error: bool = False


class Plan(BaseModel):
    """Structured output of the NL->SQL step."""
    sql: str
    label: str  # table/chart header, e.g. "Sales by region"
    chart_label: str = "bar"  # bar | line | none
    mode: str = "answer"      # answer | refuse | grain
    reason: str = ""          # short reason when mode != answer (drives the redirect)


class RunRecord(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int = 0
    question: str
    asOf: str
    masked: bool = False
    depth: str = "standard"
    depthRationale: str = ""
    semantic: List[str] = Field(default_factory=list)
    sql: str = ""
    label: str = ""
    result: List[ResultRow] = Field(default_factory=list)
    narrative: str = ""
    outcomeV: JudgeVerdict = Field(
        default_factory=lambda: JudgeVerdict(verdict="N/A", critique="")
    )
    fitV: JudgeVerdict = Field(
        default_factory=lambda: JudgeVerdict(verdict="N/A", critique="")
    )
    context: ContextManifest
    memoryDelta: List[MemoryDelta] = Field(default_factory=list)
    learned: str = ""
    assertions: List[Assertion] = Field(default_factory=list)
    trace: List[Span] = Field(default_factory=list)
    # V2 — versioning + observability
    promptVersion: int = 0
    semanticVersion: int = 0
    cost: float = 0.0       # USD, total for the turn (populated in Step 2)
    latencyMs: int = 0
    model: str = ""
    # Overnight — trace generation + specialized judges
    genDim: str = ""        # the dimension the trace generator intended
    genTag: str = ""        # lap tag, e.g. "before" / "after"
    mode: str = "answer"    # answer | refuse | grain (grain guard / refusal)
    judges: List[NamedVerdict] = Field(default_factory=list)

    def to_payload(self) -> dict:
        """JSON dict for the API/UI (assertions serialized with the 'pass' key)."""
        return self.model_dump(by_alias=True)
