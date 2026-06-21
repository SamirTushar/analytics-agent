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
    JudgeVerdict,
    Plan,
    ResultRow,
    RunRecord,
)
from app import config
from context import assembler
from data_layer.duckdb_client import DuckDBClient
from evals.l1 import runner as l1_runner
from evals.l1.assertions import EvalContext
from evals.l2 import judges as l2_judges
from evals.l2.judge_prompts import JUDGES as JUDGES_REG
from agent.contracts import NamedVerdict
from masking.vault import Vault
from memory import curator as memory_curator
from memory.stores import PersonStore, format_history
from observe.tracing import Tracer
from semantic import model as semantic_model
from store import config_store

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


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


_PLACEHOLDER = "Not yet enabled at this build stage."


def run_turn(question: str, as_of: Optional[str] = None,
             db: Optional[DuckDBClient] = None,
             history: Optional[list] = None,
             person: Optional[PersonStore] = None,
             curate: bool = True) -> RunRecord:
    db = db or DuckDBClient()
    person = person or PersonStore()
    tracer = Tracer()
    schema_text = _schema_text()
    as_of_val = _resolve_as_of(question, as_of)
    person_facts = person.facts()
    history_text = format_history(history)
    # active (editable, versioned) system prompt — V2 prompt editor
    prompt_version, system_prompt = config_store.get_active_prompt()
    semantic_version, _ = config_store.get_active_semantic()

    # 1. semantic resolve — map business terms to controlled definitions
    with tracer.span("semantic_resolve", "util"):
        semantic: List[str] = semantic_model.load().resolve(question)

    # 2. memory assemble + context fit (Context Assembler). Chat history + Person
    #    memory are assembled in; org facts are read-only reference.
    asm = assembler.assemble(
        schema_text, semantic_defs=semantic, person_facts=person_facts,
        history=history_text, budget=config.TOKEN_BUDGET,
    )

    # 3. mask — initialize the PII vault (masking is applied to result labels before
    #    the narrate call; the model never sees raw PII).
    with tracer.span("mask", "util"):
        vault = Vault()

    # 4. depth calibration
    depth, depth_rationale = depth_mod.choose_depth(question)

    # 5. NL->SQL — built from exactly the blocks the manifest marks included
    user_prompt = prompts.nl2sql_user(
        question, asm.schema_text, as_of_val,
        semantic_defs=asm.semantic, org_facts=asm.org,
        history=asm.history, fewshot=asm.fewshot,
    )
    with tracer.span("chat · nl→sql", "chat") as sp:
        plan, it, ot = llm.structured(system_prompt, user_prompt, Plan, max_tokens=700)
        sp.toks = it + ot
        sp.cost = config.cost_usd(config.MODEL_AGENT, it, ot)
    sql = plan.sql.strip().rstrip(";")
    label = plan.label or "Result"
    mode = plan.mode if plan.mode in ("answer", "refuse", "grain") else "answer"

    result: List[ResultRow] = []
    exec_error = ""
    masked = False
    data_lines = ""
    narrate_payload = ""

    if mode != "answer":
        # Grain guard / refusal: no execution, no data dump — a clean one-line redirect.
        sql = ""
        with tracer.span("execute_tool · duckdb", "tool"):
            pass
        _default = (
            "That's outside what I can answer from the orders data — I can help with sales, profit, "
            "margin, order counts and late deliveries, by region, market, category, product, or customer."
            if mode == "refuse" else
            "That grain isn't in the data — orders are recorded at region/market level, not finer. "
            "I can show this by region or market instead."
        )
        narrative = (plan.reason or "").strip() or _default
        with tracer.span(f"chat · answer ({mode})", "chat"):
            pass
    else:
        # 5. execute (guard, then run on real data via the tool)
        ok, reason = sql_guard.validate(sql)
        with tracer.span("execute_tool · duckdb", "tool") as sp:
            if ok:
                try:
                    cols, rows = db.run_select(sql)
                    result = _result_rows(cols, rows)
                except Exception as e:  # invalid SQL at runtime
                    exec_error = str(e).splitlines()[0] if str(e) else "query failed"
            else:
                exec_error = reason
            sp.error = bool(exec_error)

        # 5b. mask result labels if the query touched PII columns. SQL already ran on
        #     real data; we tokenize labels before they enter the narrate prompt.
        pii_query = bool(re.search(r"customer_name|customer_email", sql, re.I))
        masked = bool(pii_query and result)
        if masked:
            data_lines = "\n".join(
                f"{vault.tokenize(r.label)}: {r.value:,.2f}" for r in result[:25]
            )
        else:
            data_lines = _data_lines(result)
        narrate_payload = prompts.narrate_user(question, depth, as_of_val, data_lines, person_facts)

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
                narrative, it, ot = llm.text(system_prompt, narrate_payload, max_tokens=600)
                sp.toks = it + ot
                sp.cost = config.cost_usd(config.MODEL_AGENT, it, ot)
                narrative = vault.unmask(narrative)  # restore real values for the user's view

    # 7. judges — Outcome (primary) + response-fit. Judges never see raw PII: pass
    #    the masked data + a masked copy of the answer; unmask the critique for display.
    judge_answer = vault.mask_text(narrative) if masked else narrative
    if result and not exec_error:
        with tracer.span("chat · outcome judge", "judge") as sp:
            outcomeV, jit, jot = l2_judges.outcome(question, data_lines, judge_answer)
            sp.toks = jit + jot
            sp.cost = config.cost_usd(config.MODEL_JUDGE, jit, jot)
            sp.error = outcomeV.verdict == "N/A"
        outcomeV.critique = vault.unmask(outcomeV.critique)
        with tracer.span("chat · response-fit judge", "judge") as sp:
            fitV, jit, jot = l2_judges.response_fit(question, depth, judge_answer)
            sp.toks = jit + jot
            sp.cost = config.cost_usd(config.MODEL_JUDGE, jit, jot)
            sp.error = fitV.verdict == "N/A"
        fitV.critique = vault.unmask(fitV.critique)
    else:
        na = "No data returned, so the outcome judge does not apply."
        outcomeV = JudgeVerdict(verdict="N/A", critique=na)
        fitV = JudgeVerdict(verdict="N/A", critique=na)

    # 7b. specialized judges — generic, config-driven: every judge with an active
    #     prompt (beyond outcome/fit) runs here → run.judges[]. This is how a judge
    #     scaffolded in the cockpit (M4) or seeded (J1/J4/J5) wires into the suite.
    run_judges: List[NamedVerdict] = []
    for jid in config_store.active_judge_ids():
        if jid in ("outcome", "fit"):
            continue
        meta = next((j for j in JUDGES_REG if j["id"] == jid), {})
        with tracer.span(f"chat · {jid} judge", "judge") as sp:
            v, jit, jot = l2_judges.run_named(jid, question, data_lines, sql, depth, judge_answer)
            sp.toks = jit + jot
            sp.cost = config.cost_usd(config.MODEL_JUDGE, jit, jot)
            sp.error = v.verdict == "N/A"
        run_judges.append(NamedVerdict(id=jid, name=meta.get("name", jid),
                                       tag=meta.get("tag", ""), verdict=v.verdict,
                                       critique=vault.unmask(v.critique)))

    # 8. memory curator — write/update/evict Person memory; emit the delta
    memory_delta = []
    learned = ""
    if result and not exec_error and curate:
        with tracer.span("chat · memory curator", "chat") as sp:
            memory_delta, learned, cit, cot = memory_curator.curate(
                question, narrative, depth, person_facts, person
            )
            sp.toks = cit + cot
            sp.cost = config.cost_usd(config.MODEL_AGENT, cit, cot)

    trace = tracer.build()

    # 8. L1 assertions over this turn
    ctx = EvalContext(
        question=question, as_of=as_of_val, plan=plan, sql=sql, result=result,
        narrative=narrative, payload=narrate_payload, depth=depth, semantic=semantic,
        masked=masked, pii_values=vault.values, vault=vault,
        trace_text=" ".join(s.name for s in trace), db=db,
    )
    assertions = l1_runner.run(ctx)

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
        context=asm.manifest,
        memoryDelta=memory_delta,
        learned=learned,
        assertions=assertions,
        trace=trace,
        promptVersion=prompt_version,
        semanticVersion=semantic_version,
        mode=mode,
        judges=run_judges,
        cost=trace[0].cost if trace else 0.0,
        latencyMs=trace[0].ms if trace else 0,
        model=config.MODEL_AGENT,
    )
