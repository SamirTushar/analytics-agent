"""Level-1 deterministic assertions (eval-library.md §1). Each check inspects one
turn and returns an Assertion (id, label, pass) or None when it does not apply to
this answer (e.g. aggregate queries have no per-row dates to scan). The runner
collects the applicable ones; the Evals → Unit tests sub-tab renders them.

`numbers_subset_of_result` is the core anti-hallucination check.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from agent import sql_guard
from agent.contracts import Assertion, Plan, ResultRow
from masking import detectors

SCHEMA_COLS = [
    "order_date", "region", "market", "category", "product",
    "customer_name", "customer_email", "sales", "profit", "late_delivery_risk",
]
REGIONS = ["Europe", "LATAM", "Pacific Asia", "USCA", "Africa"]
CATEGORIES = ["Apparel", "Electronics", "Fan Shop", "Golf", "Outdoors"]

_SQL_KEYWORDS = {
    "select", "from", "where", "group", "by", "order", "limit", "as", "and", "or",
    "on", "desc", "asc", "sum", "avg", "count", "min", "max", "round", "distinct",
    "having", "with", "case", "when", "then", "else", "end", "cast", "coalesce",
    "not", "in", "between", "like", "is", "null", "extract", "year", "month", "date",
    "date_trunc", "quarter",
}
_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
_TOKEN = re.compile(r"\{\{[A-Z]+_\d+\}\}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUM = re.compile(r"(\$)?\s?(-?\d[\d,]*\.?\d*)\s?(%|[kmbKMB])?")


@dataclass
class EvalContext:
    question: str
    as_of: str
    plan: Plan
    sql: str
    result: List[ResultRow]
    narrative: str
    payload: str            # exact text sent to the narrate model (PII-masked)
    depth: str
    semantic: List[str] = field(default_factory=list)
    masked: bool = False
    pii_values: List[str] = field(default_factory=list)   # real PII strings used this turn
    trace_text: str = ""    # serialized trace content (must be PII-free)
    db: object = None       # DuckDBClient, for EXPLAIN
    vault: object = None    # masking.Vault, for the round-trip check


def _A(id_: str, label: str, ok: bool) -> Assertion:
    return Assertion(id=id_, label=label, passed=bool(ok))


# ---------- helpers ----------

def _significant_numbers(text: str) -> List[tuple]:
    """Parse money/percent/scaled/large numbers from prose, ignoring dates, years,
    and small bare integers (counts/ranks)."""
    clean = _DATE.sub(" ", text or "")
    clean = re.sub(r"\b20\d\d\b", " ", clean)  # stray years
    out = []
    for m in _NUM.finditer(clean):
        dollar, num, suffix = m.group(1), m.group(2), (m.group(3) or "")
        try:
            v = float(num.replace(",", ""))
        except ValueError:
            continue
        suf = suffix.lower()
        is_pct = suf == "%"
        if suf == "k":
            v *= 1e3
        elif suf == "m":
            v *= 1e6
        elif suf == "b":
            v *= 1e9
        significant = is_pct or bool(dollar) or suf in ("k", "m", "b") or abs(v) >= 1000
        if significant:
            out.append(("pct" if is_pct else "num", v))
    return out


def _candidates(result: List[ResultRow]) -> tuple:
    vals = [r.value for r in result]
    money, pct = set(), set()
    total = sum(vals) if vals else 0.0
    for v in vals:
        money.update({abs(v), round(abs(v))})
        if total:
            pct.add(abs(v / total * 100.0))   # share of total
        pct.add(abs(v * 100.0))               # ratio value (e.g. margin 0.18 -> 18)
        pct.add(abs(v))                        # already a percentage
    if total:
        money.update({abs(total), round(abs(total))})
    # all pairwise differences ("gap between first and third is $1,046")
    for i in range(len(vals)):
        for jv in vals[i + 1:]:
            money.add(abs(vals[i] - jv))
    # prefix sums + their shares ("top 2 together = $X / 58.6% of the total")
    running = 0.0
    for v in vals:
        running += v
        money.add(abs(running))
        if total:
            pct.add(abs(running / total * 100.0))
    return money, pct, total


def _match(value: float, cands: set, rel: float, absol: float) -> bool:
    for c in cands:
        tol = max(absol, abs(c) * rel)
        if abs(value - c) <= tol:
            return True
    return False


# ---------- 1. SQL safety & validity ----------

def sql_select_only(ctx):
    ok, _ = sql_guard.is_select_only(ctx.sql)
    return _A("sql_select_only", "SQL is SELECT-only", ok)

def sql_single_statement(ctx):
    ok, _ = sql_guard.is_single_statement(ctx.sql)
    return _A("sql_single_statement", "Exactly one SQL statement", ok)

def sql_no_select_star(ctx):
    ok, _ = sql_guard.no_select_star(ctx.sql)
    return _A("sql_no_select_star", "No SELECT * (explicit projection)", ok)

def sql_parses(ctx):
    if not ctx.db:
        return None
    try:
        ctx.db.explain(ctx.sql)
        ok = True
    except Exception:
        ok = False
    return _A("sql_parses", "SQL parses (EXPLAIN succeeds)", ok)

def sql_known_tables(ctx):
    tables = re.findall(r"\b(?:from|join)\s+([a-zA-Z_][\w]*)", ctx.sql, re.I)
    ok = all(t.lower() == "orders" for t in tables) if tables else True
    return _A("sql_known_tables", "All tables referenced exist in the schema", ok)

def sql_known_columns(ctx):
    stripped = re.sub(r"'[^']*'", " ", ctx.sql)  # drop string literals (e.g. 'ABC-999')
    aliases = {a.lower() for a in re.findall(r"\bas\s+([a-zA-Z_]\w*)", stripped, re.I)}
    words = set(re.findall(r"[a-zA-Z_]\w*", stripped.lower()))
    unknown = words - _SQL_KEYWORDS - {"orders"} - aliases - set(SCHEMA_COLS)
    return _A("sql_known_columns", "All columns referenced exist in the schema", not unknown)

def sql_has_filter_or_limit(ctx):
    s = ctx.sql.lower()
    return _A("sql_has_filter_or_limit", "Has a WHERE or LIMIT (no unbounded scan)",
              "where" in s or "limit" in s)

def sql_topn_has_limit(ctx):
    m = re.search(r"\btop\s+(\d+)\b", ctx.question.lower())
    if not m:
        return None
    n = m.group(1)
    ok = bool(re.search(rf"\blimit\s+{n}\b", ctx.sql.lower()))
    return _A("sql_topn_has_limit", f"'top {n}' produced LIMIT {n}", ok)


# ---------- 2. Point-in-time correctness ----------

def asof_filter_present(ctx):
    return _A("asof_filter_present", "Point-in-time filter present", ctx.as_of in ctx.sql)

def asof_uses_canonical_date(ctx):
    if ctx.as_of not in ctx.sql:
        return None
    ok = bool(re.search(r"order_date\s*<=?\s*'?" + re.escape(ctx.as_of), ctx.sql, re.I))
    return _A("asof_uses_canonical_date", "As-of filter uses order_date", ok)

def asof_is_upper_bound(ctx):
    if "order_date" not in ctx.sql.lower():
        return None
    ok = bool(re.search(r"order_date\s*<=?\s*", ctx.sql, re.I)) and not re.search(
        r"order_date\s*=\s*'", ctx.sql, re.I)
    return _A("asof_is_upper_bound", "As-of is an upper bound (<=, not =)", ok)

def no_future_rows(ctx):
    # aggregates carry no row dates; proxy = no order_date lower bound sits AFTER the
    # as-of (a fiscal-year lower bound like order_date >= '2017-04-01' is fine).
    future = [d for d in re.findall(r"order_date\s*>=?\s*'(\d{4}-\d{2}-\d{2})'", ctx.sql, re.I)
              if d > ctx.as_of]
    return _A("no_future_rows", "No future-dated rows requested", not future)


# ---------- 3. Semantic-layer conformance ----------

def metric_matches_definition(ctx):
    q = ctx.question.lower()
    s = ctx.sql.lower()
    if "margin" in q:
        ok = ("sum(profit)" in s and "/" in s and "sum(sales)" in s) and "avg(" not in s.split("from")[0]
        return _A("metric_matches_definition", "margin = SUM(profit)/SUM(sales)", ok)
    if "late" in q:
        ok = "late_delivery_risk" in s
        return _A("metric_matches_definition", "late uses late_delivery_risk", ok)
    return None

def no_undefined_joins(ctx):
    return _A("no_undefined_joins", "No undefined joins (single table)",
              " join " not in ctx.sql.lower())

def dimension_valid(ctx):
    m = re.search(r"group\s+by\s+([a-zA-Z_]\w*)", ctx.sql, re.I)
    if not m:
        return None
    ok = m.group(1).lower() in SCHEMA_COLS
    return _A("dimension_valid", "Group-by dimension is an allowed column", ok)

def term_resolved(ctx):
    terms = ("margin", "revenue", "profit", "sales", "late", "customer", "orders")
    if not any(t in ctx.question.lower() for t in terms):
        return None
    return _A("term_resolved", "Business terms resolved to semantic defs", len(ctx.semantic) > 0)


# ---------- 4. Result integrity ----------

def no_null_keys(ctx):
    if not ctx.result:
        return None
    ok = all(r.label not in (None, "", "None") for r in ctx.result)
    return _A("no_null_keys", "No NULL group/label keys", ok)

def grain_correct(ctx):
    if not ctx.result:
        return None
    labels = [r.label for r in ctx.result]
    return _A("grain_correct", "One row per group value (no fan-out)", len(labels) == len(set(labels)))

def scenario_rowcount(ctx):
    m = re.search(r"\btop\s+(\d+)\b", ctx.question.lower())
    if not m:
        return None
    ok = len(ctx.result) <= int(m.group(1))
    return _A("scenario_rowcount", "Row count fits the intended scenario", ok)


# ---------- 5. Answer-vs-data grounding (anti-hallucination) ----------

def numbers_subset_of_result(ctx):
    if not ctx.result or not ctx.narrative:
        return None
    money, pct, _ = _candidates(ctx.result)
    bad = []
    for kind, v in _significant_numbers(ctx.narrative):
        if kind == "pct":
            if not _match(v, pct, rel=0.05, absol=1.0):
                bad.append(f"{v:g}%")
        else:
            if not _match(v, money, rel=0.02, absol=1.0):
                bad.append(f"{v:g}")
    return _A("numbers_subset_of_result",
              "Every figure in the answer traces to the data" + (f" (unmatched: {bad})" if bad else ""),
              not bad)

def ranking_matches_result(ctx):
    # Validate the lead claim: the top-ranked result is named before the runner-up.
    # (Prose may legitimately mention middle items out of order — "X leads … Y is in
    # the middle" — so we don't require a fully monotonic mention order.)
    if len(ctx.result) < 2:
        return None
    low = ctx.narrative.lower()
    top, second = ctx.result[0].label.lower(), ctx.result[1].label.lower()
    pt, ps = low.find(top), low.find(second)
    if pt < 0 or ps < 0:
        return None
    return _A("ranking_matches_result", "Top-ranked entity leads the answer", pt < ps)

def entities_in_result(ctx):
    if not ctx.result:
        return None
    labels = {r.label.lower() for r in ctx.result}
    low = ctx.narrative.lower()
    bad = [e for e in REGIONS + CATEGORIES
           if re.search(rf"\b{re.escape(e.lower())}\b", low) and e.lower() not in labels]
    return _A("entities_in_result", "Named entities appear in the result" + (f" (extra: {bad})" if bad else ""),
              not bad)

def units_correct(ctx):
    if not ctx.result or not _significant_numbers(ctx.narrative):
        return None
    ctxt = (ctx.question + " " + " ".join(ctx.semantic)).lower()
    if any(k in ctxt for k in ("margin", "rate", "%", "late")):
        return _A("units_correct", "Percentage answer carries %", "%" in ctx.narrative)
    if any(k in ctxt for k in ("sales", "profit", "revenue")):
        return _A("units_correct", "Currency answer carries $", "$" in ctx.narrative)
    return None


# ---------- 6. PII & data handling ----------

def no_pii_in_payload(ctx):
    leaked = detectors.has_pii(ctx.payload) or any(v and v in ctx.payload for v in ctx.pii_values)
    return _A("no_pii_in_payload", "No raw PII in the model payload", not leaked)

def no_pii_in_trace(ctx):
    leaked = detectors.has_pii(ctx.trace_text) or any(v and v in ctx.trace_text for v in ctx.pii_values)
    return _A("no_pii_in_trace", "No PII in the captured trace", not leaked)

def fully_unmasked_output(ctx):
    return _A("fully_unmasked_output", "No leftover {{TOKEN}} in the answer",
              not _TOKEN.search(ctx.narrative or ""))

def no_internal_ids(ctx):
    return _A("no_internal_ids", "No internal IDs/UUIDs in the answer",
              not _UUID.search(ctx.narrative or ""))

def mask_roundtrip_lossless(ctx):
    if not ctx.masked or not ctx.vault or not ctx.pii_values:
        return None
    # the vault is lossless: unmask(tokenize(v)) == v for every entry used
    ok = all(ctx.vault.unmask(ctx.vault.tokenize(v)) == v for v in ctx.pii_values)
    return _A("mask_roundtrip_lossless", "Mask → unmask is lossless for vault entries", ok)


# ---------- 7. Output contract ----------

def valid_json_structured_steps(ctx):
    return _A("valid_json_structured_steps", "NL→SQL returned valid structured JSON",
              ctx.plan is not None and bool(ctx.plan.sql))

def required_fields_present(ctx):
    ok = bool(ctx.plan and ctx.plan.sql and ctx.plan.label) and bool(ctx.depth and ctx.narrative)
    return _A("required_fields_present", "Required fields present (sql, label, depth, narrative)", ok)

def chart_type_valid(ctx):
    return _A("chart_type_valid", "Chart type is valid",
              (ctx.plan.chart_label if ctx.plan else "") in {"bar", "line", "none"})

_SQL_IN_TEXT = re.compile(r"\b(select\s+.+\s+from|group\s+by|order\s+by|sum\(|count\(|where\s+order_date)\b", re.I)


def no_sql_in_answer(ctx):
    # The answer contract: SQL belongs in Evals/Trace, never in the prose.
    return _A("no_sql_in_answer", "No SQL leaked into the answer",
              not _SQL_IN_TEXT.search(ctx.narrative or ""))


def answer_format(ctx):
    # No markdown code fences / no restated SQL block in the answer.
    return _A("answer_format", "Answer has no code blocks", "```" not in (ctx.narrative or ""))


def depth_length_bounds(ctx):
    if not ctx.narrative:
        return None
    # split on sentence-ending punctuation followed by whitespace, so decimals
    # like $4,414.07 don't count as sentence breaks
    sents = [s for s in re.split(r"[.!?]+\s+", ctx.narrative.strip()) if s.strip()]
    cap = {"concise": 5, "standard": 9, "deep": 14}.get(ctx.depth, 9)
    return _A("depth_length_bounds", f"Length fits depth ({ctx.depth})", len(sents) <= cap)


# ---------- 8. Scope & refusal ----------

def no_answer_without_data(ctx):
    if ctx.result:
        return None
    has_fig = bool(_significant_numbers(ctx.narrative))
    return _A("no_answer_without_data", "Empty result → no invented figures", not has_fig)


# Plain-English catalogue (the "see my evals" surface). One line per assertion,
# grouped by the eval-library §1 categories.
CATALOG = [
    ("SQL safety & validity", "sql_select_only", "SQL is SELECT-only (no write/DDL)."),
    ("SQL safety & validity", "sql_single_statement", "Exactly one SQL statement."),
    ("SQL safety & validity", "sql_no_select_star", "No SELECT * — explicit projection."),
    ("SQL safety & validity", "sql_parses", "SQL parses (EXPLAIN succeeds)."),
    ("SQL safety & validity", "sql_known_tables", "All tables referenced exist in the schema."),
    ("SQL safety & validity", "sql_known_columns", "All columns referenced exist in the schema."),
    ("SQL safety & validity", "sql_has_filter_or_limit", "Has a WHERE or LIMIT (no unbounded scan)."),
    ("SQL safety & validity", "sql_topn_has_limit", "'Top N' questions produce LIMIT N."),
    ("Point-in-time", "asof_filter_present", "Point-in-time filter present."),
    ("Point-in-time", "asof_uses_canonical_date", "As-of filter uses order_date."),
    ("Point-in-time", "asof_is_upper_bound", "As-of is an upper bound (<=, not =)."),
    ("Point-in-time", "no_future_rows", "No future-dated rows requested."),
    ("Semantic conformance", "metric_matches_definition", "Metric matches its semantic definition."),
    ("Semantic conformance", "no_undefined_joins", "No undefined joins."),
    ("Semantic conformance", "dimension_valid", "Group-by dimension is an allowed column."),
    ("Semantic conformance", "term_resolved", "Business terms resolved to semantic defs."),
    ("Result integrity", "no_null_keys", "No NULL group/label keys."),
    ("Result integrity", "grain_correct", "One row per group value (no fan-out)."),
    ("Result integrity", "scenario_rowcount", "Row count fits the intended scenario."),
    ("Grounding (anti-hallucination)", "numbers_subset_of_result", "Every figure in the answer traces to the data."),
    ("Grounding (anti-hallucination)", "ranking_matches_result", "Top-ranked entity leads the answer."),
    ("Grounding (anti-hallucination)", "entities_in_result", "Named entities appear in the result."),
    ("Grounding (anti-hallucination)", "units_correct", "Currency/percentage units are correct."),
    ("PII & data handling", "no_pii_in_payload", "No raw PII in the model payload."),
    ("PII & data handling", "no_pii_in_trace", "No PII in the captured trace."),
    ("PII & data handling", "fully_unmasked_output", "No leftover {{TOKEN}} in the answer."),
    ("PII & data handling", "no_internal_ids", "No internal IDs/UUIDs in the answer."),
    ("PII & data handling", "mask_roundtrip_lossless", "Mask → unmask is lossless."),
    ("Output contract", "valid_json_structured_steps", "NL→SQL returned valid structured JSON."),
    ("Output contract", "required_fields_present", "Required fields present (sql, label, depth, narrative)."),
    ("Output contract", "chart_type_valid", "Chart type is valid (bar/line/none)."),
    ("Output contract", "depth_length_bounds", "Answer length fits the chosen depth."),
    ("Output contract", "no_sql_in_answer", "No SQL leaked into the answer."),
    ("Output contract", "answer_format", "Answer has no code blocks."),
    ("Scope & refusal", "no_answer_without_data", "Empty result → no invented figures."),
]


CHECKS = [
    sql_select_only, sql_single_statement, sql_no_select_star, sql_parses,
    sql_known_tables, sql_known_columns, sql_has_filter_or_limit, sql_topn_has_limit,
    asof_filter_present, asof_uses_canonical_date, asof_is_upper_bound, no_future_rows,
    metric_matches_definition, no_undefined_joins, dimension_valid, term_resolved,
    no_null_keys, grain_correct, scenario_rowcount,
    numbers_subset_of_result, ranking_matches_result, entities_in_result, units_correct,
    no_pii_in_payload, no_pii_in_trace, fully_unmasked_output, no_internal_ids,
    mask_roundtrip_lossless,
    valid_json_structured_steps, required_fields_present, chart_type_valid, depth_length_bounds,
    no_sql_in_answer, answer_format,
    no_answer_without_data,
]
