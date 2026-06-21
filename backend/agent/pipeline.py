"""The turn pipeline (framework-agnostic — no FastAPI imports).

Flow: semantic resolve -> memory assemble -> mask -> NL->SQL -> execute ->
depth-calibrated narrate -> unmask -> assemble RunRecord.

In Stage 1 the semantic/memory/mask/judge/assertion steps are honest placeholders
(empty lists / N/A verdicts); each later stage fills its slot without changing this
shape. Every step is wrapped in a tracer span so the Trace tab shows real latencies
and token counts.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from agent import depth as depth_mod
from agent import llm, prompts, sql_guard
from agent.contracts import (
    Block,
    ContextManifest,
    JudgeVerdict,
    Plan,
    ResultRow,
    RunRecord,
)
from app import config
from data_layer.duckdb_client import DuckDBClient
from observe.tracing import Tracer

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _approx_tokens(s: str) -> int:
    return max(0, len(s or "") // 4)


def _resolve_as_of(question: str, override: Optional[str]) -> str:
    if override and _DATE_RE.fullmatch(override.strip()):
        return override.strip()
    m = _DATE_RE.search(question)
    return m.group(0) if m else config.DEFAULT_ASOF


def _schema_text() -> str:
    try:
        return config.SCHEMA_MD.read_text()
    except Exception:
        return "orders(order_date, region, market, category, product, customer_name, customer_email, sales, profit, late_delivery_risk)"


def _result_rows(cols: List[str], rows: List[tuple], cap: int = 50) -> List[ResultRow]:
    out: List[ResultRow] = []
    for r in rows[:cap]:
        if len(r) == 0:
            continue
        if len(r) == 1:
            label = cols[0]
            val = r[0]
        else:
            label = r[0]
            val = r[-1]
        try:
            value = float(val) if val is not None else 0.0
        except (TypeError, ValueError):
            value = 0.0
        out.append(ResultRow(label=str(label), value=value))
    return out


def _data_lines(result: List[ResultRow]) -> str:
    if not result:
        return "(no rows)"
    return "\n".join(f"{r.label}: {r.value:,.2f}" for r in result[:25])


def _stage1_context(question: str, schema_text: str, nl2sql_user: str) -> ContextManifest:
    """A minimal but real manifest so the Context tab renders. Stage 2 replaces this
    with the budget-fitting Context Assembler."""
    blocks = [
        Block(name="System instructions", tokens=_approx_tokens(prompts.SYS_INSTR),
              included=True, text=prompts.SYS_INSTR),
        Block(name="Retrieved schema (orders)", tokens=_approx_tokens(schema_text),
              included=True, text=schema_text),
        Block(name="Few-shot exemplars (2)", tokens=_approx_tokens(prompts.FEWSHOT),
              included=True, text=prompts.FEWSHOT),
        Block(name="User question", tokens=_approx_tokens(question), included=True,
              text=question),
    ]
    used = sum(b.tokens for b in blocks)
    return ContextManifest(limit=config.TOKEN_BUDGET, used=used, blocks=blocks)


_PLACEHOLDER = "Not yet enabled at this build stage."


def run_turn(question: str, as_of: Optional[str] = None,
             db: Optional[DuckDBClient] = None) -> RunRecord:
    db = db or DuckDBClient()
    tracer = Tracer()
    schema_text = _schema_text()
    as_of_val = _resolve_as_of(question, as_of)

    # 1. semantic resolve (Stage 3) — placeholder
    with tracer.span("semantic_resolve", "util"):
        semantic: List[str] = []

    # 2. mask (Stage 4) — placeholder
    with tracer.span("mask", "util"):
        masked = False

    # 3. depth calibration
    depth, depth_rationale = depth_mod.choose_depth(question)

    # 4. NL->SQL
    user_prompt = prompts.nl2sql_user(question, schema_text, as_of_val, semantic)
    with tracer.span("chat · nl→sql", "chat") as sp:
        plan, it, ot = llm.structured(prompts.SYS_INSTR, user_prompt, Plan, max_tokens=700)
        sp.toks = it + ot
    sql = plan.sql.strip().rstrip(";")
    label = plan.label or "Result"

    # 5. execute (guard, then run on real data via the tool)
    result: List[ResultRow] = []
    exec_error = ""
    ok, reason = sql_guard.validate(sql)
    with tracer.span("execute_tool · duckdb", "tool"):
        if ok:
            try:
                cols, rows = db.run_select(sql)
                result = _result_rows(cols, rows)
            except Exception as e:  # invalid SQL at runtime
                exec_error = str(e).splitlines()[0] if str(e) else "query failed"
        else:
            exec_error = reason

    # 6. narrate (depth-calibrated)
    with tracer.span(f"chat · answer (depth: {depth})", "chat") as sp:
        if exec_error:
            narrative = (
                f"I couldn't run a valid query for that ({exec_error}). "
                "Try rephrasing in terms of sales, profit, margin, regions, categories, or customers."
            )
        elif not result:
            narrative = "That query returned no rows for the given period, so there's nothing to report."
        else:
            narrative, it, ot = llm.text(
                prompts.SYS_INSTR,
                prompts.narrate_user(question, depth, as_of_val, _data_lines(result)),
                max_tokens=600,
            )
            sp.toks = it + ot

    # 7. judges (Stage 7) — honest placeholders
    outcomeV = JudgeVerdict(verdict="N/A", critique=_PLACEHOLDER)
    fitV = JudgeVerdict(verdict="N/A", critique=_PLACEHOLDER)

    context = _stage1_context(question, schema_text, user_prompt)

    return RunRecord(
        question=question,
        asOf=as_of_val,
        masked=masked,
        depth=depth,
        depthRationale=depth_rationale,
        semantic=semantic,
        sql=sql,
        label=label,
        result=result,
        narrative=narrative,
        outcomeV=outcomeV,
        fitV=fitV,
        context=context,
        memoryDelta=[],   # Stage 5
        learned="",        # Stage 5
        assertions=[],     # Stage 4
        trace=tracer.build(),
    )
