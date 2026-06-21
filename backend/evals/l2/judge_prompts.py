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
