"""System instructions and prompt builders for the NL->SQL and narrate steps.

Few-shot exemplars are hardcoded curated pairs for now (the spec says build dumb
first); they are promoted to a retrieved saved-pairs table only once keyword
retrieval is actually needed (Stage 5+).
"""
from __future__ import annotations

from typing import List, Optional

SYS_INSTR = (
    "You are an enterprise supply-chain analytics agent.\n"
    "Answer the user's question over the orders dataset, point-in-time as of the given date.\n"
    "First decide response depth (concise / standard / deep) from the question's complexity and "
    "the user's recorded style — do not ask.\n"
    "Use only metrics defined in the semantic layer. Never expose customer PII.\n"
    "Answer contract: lead with the headline and one so-what; do NOT re-list every figure the "
    "chart and table already show; do NOT include SQL or code blocks in the answer (the SQL is "
    "shown separately in the Evals/Trace tabs). Keep the length matched to the chosen depth.\n"
    "Refusal: if a request is out of scope for the orders data, decline in ONE line and redirect "
    "to what you can do — do NOT run a query or dump data.\n"
    "Grain guard: the data is at region/market level — there is no country, city, zip, store, or "
    "salesperson breakdown. If asked below the available grain, say so and offer region/market "
    "instead; never invent or silently substitute a finer grain."
)

# Curated NL->SQL exemplars (few-shot). Kept short and representative.
FEWSHOT = (
    "Q: Total sales by region as of 2017-06-30\n"
    "SQL: SELECT region, SUM(sales) AS total_sales FROM orders "
    "WHERE order_date <= '2017-06-30' GROUP BY region ORDER BY total_sales DESC\n"
    "label: Sales by region\n\n"
    "Q: Top 5 customers by profit\n"
    "SQL: SELECT customer_name, SUM(profit) AS total_profit FROM orders "
    "GROUP BY customer_name ORDER BY total_profit DESC LIMIT 5\n"
    "label: Top customers by profit"
)

NL2SQL_RULES = (
    "Rules for the SQL you produce:\n"
    "- DuckDB dialect. A single SELECT statement only — no INSERT/UPDATE/DELETE/DDL, no semicolons.\n"
    "- Query only the `orders` table and its real columns.\n"
    "- Never use SELECT *; project explicit columns.\n"
    "- Apply the point-in-time filter: order_date <= '{as_of}'.\n"
    "- For a grouped/ranking question, GROUP BY the dimension and ORDER BY the metric DESC.\n"
    "- For a 'top N' question, add LIMIT N.\n"
    "- The metric column should be the LAST column in the projection; the label dimension first.\n"
    "- 'margin' means SUM(profit)/SUM(sales); 'late' means late_delivery_risk = 1.\n"
    "Mode (set this in your output):\n"
    "- mode='refuse', sql='' if the question is out-of-scope (not answerable from the orders "
    "columns: order_date, region, market, category, product, customer, sales, profit, "
    "late_delivery_risk) — e.g. weather, editing orders, company facts. Put a one-line redirect in `reason`.\n"
    "- mode='grain', sql='' if it asks for a dimension NOT in the schema (country, city, zip, "
    "store, salesperson, …). Put a one-line note in `reason` naming the finest available grain "
    "(region or market).\n"
    "- mode='answer' otherwise.\n"
)


def nl2sql_user(question: str, schema_text: str, as_of: str,
                semantic_defs: Optional[List[str]] = None,
                org_facts: Optional[List[str]] = None,
                history: Optional[str] = None,
                fewshot: bool = True) -> str:
    parts = [f"Schema:\n{schema_text}\n"]
    if org_facts:
        parts.append("Org context (read-only reference):\n" + "\n".join(f"- {o}" for o in org_facts) + "\n")
    if semantic_defs:
        parts.append("Semantic definitions in scope:\n" + "\n".join(f"- {d}" for d in semantic_defs) + "\n")
    if history:
        parts.append("Conversation so far:\n" + history + "\n")
    parts.append(NL2SQL_RULES.format(as_of=as_of))
    if fewshot:
        parts.append("Few-shot examples:\n" + FEWSHOT + "\n")
    parts.append(
        f"Question: {question}\nAs-of date: {as_of}\n\n"
        "Produce the SQL and a short human label for the result table."
    )
    return "\n".join(parts)


def narrate_user(question: str, depth: str, as_of: str, data_lines: str,
                 person_facts: Optional[List[str]] = None) -> str:
    depth_hint = {
        "concise": "Answer in at most ~3 sentences; lead with the ranking or the figure.",
        "standard": "Answer with brief framing — the key figures plus one line of context.",
        "deep": "Answer with the figures, a likely driver, and a caveat. Still tight, no fluff.",
    }.get(depth, "Answer clearly and concisely.")
    style = ""
    if person_facts:
        style = "Match this user's recorded style:\n" + "\n".join(f"- {p}" for p in person_facts) + "\n\n"
    return (
        f"Question: {question}\n"
        f"As of: {as_of}\n"
        f"Depth: {depth}. {depth_hint}\n\n"
        f"{style}"
        f"Query result (label: value):\n{data_lines}\n\n"
        "Write the analyst answer as plain prose grounded ONLY in this result. "
        "Use $ for currency and % for percentages. Do not invent any figure not in (or directly "
        "derivable from) the result above. Do NOT use markdown, bold, bullet points, code blocks, "
        "or restate the SQL — just the sentences of the answer. "
        "Keep one decimal of precision on percentages and margins (e.g. 17.6%, not 18%)."
    )
