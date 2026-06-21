"""Lightweight in-process span recorder. Produces the trace[] waterfall the UI
renders (invoke_agent root + sequential child spans, each {name,start,ms,kind,toks}),
with real latencies and token counts. An in-process recorder (rather than a Jaeger/
OTLP collector) keeps the trace self-contained and broadcast-safe for a local demo;
it can be swapped for an OTel exporter later without changing the run-record shape.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import List

from agent.contracts import Span


@dataclass
class _Rec:
    name: str
    kind: str
    ms: int = 0
    toks: int = 0
    cost: float = 0.0
    error: bool = False


@dataclass
class Tracer:
    _recs: List[_Rec] = field(default_factory=list)

    @contextmanager
    def span(self, name: str, kind: str):
        rec = _Rec(name=name, kind=kind)
        self._recs.append(rec)
        t0 = time.perf_counter()
        try:
            yield rec
        finally:
            rec.ms = int((time.perf_counter() - t0) * 1000)

    def build(self) -> List[Span]:
        total_ms = sum(r.ms for r in self._recs)
        total_toks = sum(r.toks for r in self._recs)
        total_cost = round(sum(r.cost for r in self._recs), 6)
        any_err = any(r.error for r in self._recs)
        spans = [Span(name="invoke_agent", start=0, ms=total_ms, kind="root",
                      toks=total_toks, cost=total_cost, error=any_err)]
        cur = 0
        for r in self._recs:
            spans.append(Span(name=r.name, start=cur, ms=r.ms, kind=r.kind,
                              toks=r.toks, cost=r.cost, error=r.error))
            cur += r.ms
        return spans
