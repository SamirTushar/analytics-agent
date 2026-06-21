"""The promotion gates (eval-studio-design.md §5). A candidate annotation must clear
these before it enters the library — review and promotion are separate steps, and
"an expert made it" is not sufficient. The judge-alignment regression gate is the
strongest automated check: a good-LOOKING eval that actually degrades the judge does
not get in.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import List

from evals.l2 import alignment


def critique_quality(critique: str) -> dict:
    """Specific, cites a value/rule, detailed enough to be a few-shot example."""
    c = (critique or "").strip()
    cites = bool(re.search(r"\d", c)) or bool(re.search(
        r"\b(margin|profit|sales|region|category|customer|late|fiscal|metric|rank|order_date|target)\b",
        c, re.I))
    ok = len(c) >= 25 and cites and c.lower() not in ("looks wrong", "wrong", "bad")
    reason = "ok" if ok else ("too short" if len(c) < 25 else "must cite a value or rule")
    return {"pass": ok, "reason": reason}


def dedup(candidate: dict, library: List[dict]) -> dict:
    """A near-duplicate of an existing eval is merged/skipped — the library shouldn't bloat."""
    cq = (candidate.get("question") or "").lower()
    for e in library:
        if SequenceMatcher(None, cq, (e.get("question") or "").lower()).ratio() > 0.9 \
                and e.get("verdict") == candidate.get("verdict"):
            return {"pass": False, "reason": f"near-duplicate of library entry #{e['id']}"}
    return {"pass": True, "reason": "novel"}


def _fewshot(candidate: dict) -> str:
    return (f"Q: {candidate.get('question','')}\nA: {candidate.get('answer','')}\n"
            f"CRITIQUE: {candidate.get('critique','')}\nVERDICT: {candidate.get('verdict','')}")


def judge_alignment_regression(candidate: dict, gold: List[dict]) -> dict:
    """Re-run judge alignment on the gold set WITH the candidate as a few-shot example.
    If precision or recall drops vs baseline, reject — the strongest gate."""
    if not gold:
        return {"pass": True, "reason": "no gold set", "baseline": None, "candidate": None}
    base = alignment.evaluate(gold)
    cand = alignment.evaluate(gold, extra_fewshot=_fewshot(candidate))
    drop = cand["precision"] < base["precision"] or cand["recall"] < base["recall"]
    return {
        "pass": not drop,
        "reason": "no regression" if not drop else "precision/recall dropped on the gold set",
        "baseline": base, "candidate": cand,
    }


def run_gates(candidate: dict, library: List[dict], gold: List[dict], is_principal: bool) -> dict:
    gates = {
        "critique_quality": critique_quality(candidate.get("critique", "")),
        "dedup": dedup(candidate, library),
        "judge_alignment_regression": judge_alignment_regression(candidate, gold),
        "principal_approval": {"pass": bool(is_principal),
                               "reason": "approved by principal expert" if is_principal
                               else "requires principal-expert approval"},
    }
    gates_ok = all(g["pass"] for g in gates.values())
    return {"gates": gates, "ok": gates_ok}
