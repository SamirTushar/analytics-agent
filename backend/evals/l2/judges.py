"""The LLM judges. Each returns {critique, verdict} (critique first), verdict ∈
PASS|FAIL. Judge model = config.MODEL_JUDGE. Judges never see raw PII — pass the
masked data/answer; unmask the critique for display.

Specialized judges (J1 groundedness, J2 completeness, J4 metric, J5 refusal,
J6 insight, J7 style) are intentionally NOT wired yet — they are earned by error
analysis (Stage 8). Their prompt cores live in eval-library §L2.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from agent import llm
from agent.contracts import JudgeVerdict
from app import config
from evals.l2 import judge_prompts as P
from store import config_store


class _JudgeOut(BaseModel):
    critique: str = Field(description="the critique, written first")
    verdict: str = Field(description="PASS or FAIL")


def _normalize(v: str) -> str:
    return "FAIL" if str(v).strip().upper().startswith("F") else "PASS"


def _run(system: str, user: str, model: str = None):
    """Returns (JudgeVerdict, input_tokens, output_tokens) so spans can carry cost."""
    try:
        out, it, ot = llm.structured(system, user, _JudgeOut, model=model or config.MODEL_JUDGE,
                                     max_tokens=400)
        return JudgeVerdict(verdict=_normalize(out.verdict), critique=out.critique.strip()), it, ot
    except Exception as e:
        return JudgeVerdict(verdict="N/A", critique=f"judge error: {e}"), 0, 0


def outcome(question: str, data_lines: str, answer: str, model: str = None, extra_fewshot: str = ""):
    system = config_store.get_active_judge("outcome")[1] or P.OUTCOME_SYS
    if extra_fewshot:
        system = system + "\n\nAdditional expert-labeled example:\n" + extra_fewshot
    return _run(system, P.outcome_user(question, data_lines, answer), model)


def response_fit(question: str, depth: str, answer: str, model: str = None):
    system = config_store.get_active_judge("fit")[1] or P.FIT_SYS
    return _run(system, P.fit_user(question, depth, answer), model)


def run_named(judge_id: str, question: str, data_lines: str, sql: str, depth: str,
              answer: str, model: str = None):
    """Generic runner for any specialized judge: loads its active prompt (the system),
    passes a generic context payload. Returns (JudgeVerdict, it, ot). This is what makes
    a scaffolded/seeded judge execute without bespoke code."""
    system = config_store.get_active_judge(judge_id)[1]
    if not system:
        return JudgeVerdict(verdict="N/A", critique="no active prompt"), 0, 0
    user = (f"QUESTION: {question}\nDEPTH: {depth}\nSQL: {sql or '(none)'}\n"
            f"DATA (label: value):\n{data_lines or '(none)'}\nANSWER: {answer}")
    return _run(system, user, model)
