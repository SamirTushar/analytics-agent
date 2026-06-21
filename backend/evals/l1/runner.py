"""Runs the L1 assertion suite over one turn and returns the applicable results."""
from __future__ import annotations

from typing import List, Tuple

from agent.contracts import Assertion
from evals.l1 import assertions as A


def run(ctx: A.EvalContext) -> List[Assertion]:
    out: List[Assertion] = []
    for check in A.CHECKS:
        try:
            res = check(ctx)
        except Exception as e:  # a broken check must never crash a turn
            res = Assertion(id=getattr(check, "__name__", "check"),
                            label=f"{getattr(check, '__name__', 'check')} (errored: {e})",
                            passed=False)
        if res is not None:
            out.append(res)
    return out


def pass_rate(results: List[Assertion]) -> Tuple[int, int]:
    passed = sum(1 for r in results if r.passed)
    return passed, len(results)
