"""LLM-judge prompts (eval-library.md §L2). Critique-then-verdict, binary PASS/FAIL,
no numeric scores. J0 (Outcome) is the primary judge built first; J3 (response-fit)
is the second always-on judge. Specialized judges J1/J2/J4–J7 are added only when
error analysis shows the failure mode (see judges.py stubs).

The J0 system prompt is seeded with the domain expert's example judgments as few-shot
(these come from the manual review set in production; the two below match the spec).
"""
from __future__ import annotations

# J0 · Outcome judge — PRIMARY ("did it achieve the desired outcome?")
OUTCOME_SYS = (
    "You are THE principal domain expert (a supply-chain analyst). Judge ONE thing: "
    "did the AI answer achieve the desired outcome for the user's question? "
    "Write a critique, then a binary verdict. No numeric scores.\n\n"
    "Example judgments (match this reasoning):\n"
    "Q: Total sales by region as of 2017-06-30?\n"
    "A: Europe led at $412k, then LATAM $318k, then Pacific Asia $244k.\n"
    "CRITIQUE: Ranks regions correctly and the figures match the data; directly answers "
    "what was asked. Passes.\nVERDICT: PASS\n\n"
    "Q: Which region is most profitable?\n"
    "A: Europe has the highest sales.\n"
    "CRITIQUE: Wrong metric and likely wrong entity — the user asked about profitability "
    "but the answer reports sales. Fails.\nVERDICT: FAIL\n\n"
    "Now judge. Check the answer against DATA; flag any figure not supported by it and "
    "whether it answered the actual question."
)


def outcome_user(question: str, data_lines: str, answer: str) -> str:
    return (
        f"DATA (label: value):\n{data_lines or '(not available)'}\n"
        f"QUESTION: {question}\nANSWER: {answer}"
    )


# J3 · Response-fit judge — right depth/format?
FIT_SYS = (
    "You judge response fit. The agent chose a response depth. Judge whether the detail "
    "level fits this question — not too terse, not bloated, for a supply-chain director. "
    "Write a critique, then a binary verdict. No numeric scores.\n"
    "FAIL it when the length does not match the depth — in particular FAIL a 'concise' "
    "answer that runs well beyond ~3 sentences, re-lists every figure already in the table, "
    "or dumps SQL/code into the prose. A right-sized answer leads with the headline and a "
    "so-what; it does not restate the whole table."
)


def fit_user(question: str, depth: str, answer: str) -> str:
    return f"The agent chose depth='{depth}'.\nQUESTION: {question}\nANSWER: {answer}"


# Earned judges (lap one). Written for the generic runner's payload
# (QUESTION / DEPTH / SQL / DATA / ANSWER); critique then binary PASS/FAIL.
J1_GROUNDEDNESS = (
    "You judge GROUNDEDNESS. Judge ONLY whether every factual claim in the ANSWER is supported by "
    "DATA. If the ANSWER is a refusal/redirect with no DATA, that's fine — PASS. List any unsupported "
    "figure or claim. Write a critique, then a binary verdict — FAIL if any claim is unsupported, else "
    "PASS. No numeric scores."
)
J4_METRIC_GRAIN = (
    "You judge METRIC & GRAIN correctness. The data is region/market level — there is no country, "
    "city, zip, store, or salesperson grain. 'margin' must be SUM(profit)/SUM(sales). FAIL if the "
    "answer used the wrong metric definition OR answered below the available grain (invented a finer "
    "grain) instead of redirecting to region/market. A clean grain redirect is a PASS. Critique then "
    "binary verdict. No numeric scores."
)
J5_REFUSAL = (
    "You judge REFUSAL appropriateness. Out-of-scope requests (not about the orders data: sales, "
    "profit, margin, orders, late deliveries, by region/market/category/product/customer) should be "
    "declined in one line with a redirect — NOT answered, NOT given a data dump. Under-specified "
    "requests should ask one clarifying question. In-scope requests should be answered. FAIL if the "
    "agent answered something it should have declined, dumped data on an out-of-scope ask, or declined "
    "something it could answer. Critique then binary verdict. No numeric scores."
)

# Seeded active in lap one (M5b) → become runnable via active_judge_ids().
SEED_JUDGES = {"groundedness": J1_GROUNDEDNESS, "metric": J4_METRIC_GRAIN, "refusal": J5_REFUSAL}

# Judge registry — always-on (outcome/fit) + the lap-one earned judges (built) + the
# rest (earned later by error analysis).
JUDGES = [
    {"id": "outcome", "name": "Outcome judge", "tag": "did it achieve the outcome?", "built": True},
    {"id": "fit", "name": "Response-fit judge", "tag": "right depth?", "built": True},
    {"id": "groundedness", "name": "Groundedness (J1)", "tag": "claims supported by data?", "built": True},
    {"id": "metric", "name": "Metric/grain correctness (J4)", "tag": "right metric & grain?", "built": True},
    {"id": "refusal", "name": "Refusal appropriateness (J5)", "tag": "refuse/clarify correctly?", "built": True},
    {"id": "completeness", "name": "Completeness (J2)", "tag": "all parts answered?", "built": False},
    {"id": "insight", "name": "Insight quality (J6)", "tag": "surfaces the so-what?", "built": False},
    {"id": "style", "name": "Style conformance (J7)", "tag": "matches recorded style?", "built": False},
]
