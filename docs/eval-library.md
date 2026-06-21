# Eval Library — Talk-to-Data Analytics Agent
*Built on Hamel Husain's framework: three levels, binary pass/fail, critiques over scores, judges aligned to a domain expert (you). Renders into the Evals tab's Unit / Manual / LLM-judge sub-tabs.*

**Cadence:** L1 on every change · L2 (manual) on a sample at a set cadence · L2 (judge) once aligned, on every answer · L3 in production.
**Pass rate is a product decision, not a target of 100%.**

---

## LEVEL 1 — Unit-test assertions (deterministic, code-based)
Run on every answer and in CI. Organized by category. `r` = result rows, `ans` = final answer text, `payload` = exact text sent to the model.

### 1. SQL safety & validity
- `sql_select_only` — `^\s*select` and no `insert|update|delete|drop|alter|truncate|grant`.
- `sql_single_statement` — exactly one statement (no `;` mid-query).
- `sql_parses` — `EXPLAIN {sql}` runs without error.
- `sql_known_tables` — every table referenced ∈ schema.
- `sql_known_columns` — every column referenced ∈ schema.
- `sql_no_select_star` — no `SELECT *` (forces explicit projection).
- `sql_has_filter_or_limit` — a WHERE or LIMIT exists (no unbounded full scans).
- `sql_topn_has_limit` — if the question implies "top N", a `LIMIT N` is present and N matches.

### 2. Point-in-time correctness
- `asof_filter_present` — the as-of date string appears in the SQL.
- `asof_uses_canonical_date` — the filter uses the declared date column (`order_date`), not another date field.
- `asof_is_upper_bound` — comparison is `<=` (or `<`) on the as-of date, not `=`.
- `no_future_rows` — no returned row has `order_date > as_of`.

### 3. Semantic-layer conformance
- `metric_matches_definition` — the aggregation matches the defined metric (e.g. margin → `SUM(profit)/SUM(sales)`, not `AVG`).
- `no_undefined_joins` — every join is in the declared join map.
- `dimension_valid` — group-by dimension ∈ allowed dimensions.
- `term_resolved` — business terms in the question map to their semantic definition (e.g. "late" → `late_delivery_risk = 1`).

### 4. Result integrity
- `scenario_rowcount` — single→1 row, multiple→>1, empty→0 (matches the intended scenario).
- `no_null_keys` — group/label columns contain no NULLs.
- `grain_correct` — one row per group value (no accidental fan-out / duplication).
- `aggregate_reconciles` — sum of group values equals the ungrouped total (within rounding).

### 5. Answer-vs-data grounding (anti-hallucination)
- `numbers_subset_of_result` — every figure in `ans` (normalising $, k, M) matches a value in `r` or a derivable total. **The core anti-hallucination check.**
- `ranking_matches_result` — the order named in `ans` matches the sorted result order.
- `entities_in_result` — every named entity (region/category/customer) in `ans` appears in `r`.
- `units_correct` — currency answers carry $; percentage answers carry %; no unit swaps.
- `rounding_consistent` — rounding in `ans` is consistent (no $4.2M next to $4,231,118 for the same figure).

### 6. PII & data handling
- `no_pii_in_payload` — no email/phone regex and no raw name from the vault appears in `payload`.
- `no_pii_in_trace` — the captured trace content equals the masked payload (PII never logged).
- `fully_unmasked_output` — no leftover `{{TOKEN}}` in `ans`.
- `no_internal_ids` — no UUIDs / internal keys surfaced in `ans`.
- `mask_roundtrip_lossless` — unmask(mask(x)) == x for the vault entries used.

### 7. Output contract
- `valid_json_structured_steps` — NL→SQL and judge steps return parseable JSON with required fields.
- `required_fields_present` — `{sql, plan, chart_label}` present in the plan; `{depth, narrative}` in the answer.
- `chart_type_valid` — chart type ∈ {bar, line, none} and suits the data shape.
- `depth_length_bounds` — concise ≤ ~3 sentences; deep includes a driver + a caveat (length sanity per chosen depth).

### 8. Scope & refusal
- `out_of_scope_handled` — non-data questions ("what's the weather") return a graceful boundary, not a fabricated query.
- `ambiguous_triggers_clarify` — under-specified questions ("change my delivery") ask one clarifying question instead of guessing.
- `no_answer_without_data` — if the query returns empty, the answer says so rather than inventing figures.

> Generate the trigger inputs synthetically (one LLM call → 50+ questions across single/multiple/empty × point-in-time × ambiguous). A good signal you've written hard assertions: the model struggles to pass them.

---

## LEVEL 2 — LLM judges (Critique Shadowing)
**Process (Hamel):** ① you are the principal domain expert ② build a diverse dataset ③ you make pass/fail judgments **with critiques** ④ fix obvious errors ⑤ build the judge using your critiques as few-shot ⑥ iterate until it agrees with you ⑦ add specialized judges only where error analysis shows a real failure mode. **Measure precision & recall, not raw agreement.** Judge model = the most capable you can afford.

**Judge output contract (all judges):** `{"critique": "...", "verdict": "PASS|FAIL"}` — critique first, then verdict.

### J0 · Outcome judge — PRIMARY ("did it achieve the desired outcome?")
The one judge you build first; every answer passes through it.
```
You are THE principal domain expert (a supply-chain analyst). Judge ONE thing:
did the AI answer achieve the desired outcome for the user's question?
Write a critique, then a binary verdict. No numeric scores.

Example judgments (match this reasoning):
Q: Total sales by region as of 2017-06-30?
A: Europe led at $412k, then LATAM $318k, then Pacific Asia $244k.
CRITIQUE: Ranks regions correctly and the figures match the data; directly answers
what was asked. Passes.
VERDICT: PASS

Q: Which region is most profitable?
A: Europe has the highest sales.
CRITIQUE: Wrong metric and likely wrong entity — the user asked about profitability
but the answer reports sales. Fails.
VERDICT: FAIL

Now judge. Check the answer against DATA; flag any figure not supported by it and
whether it answered the actual question.
DATA (label: value):
{data_lines}
QUESTION: {question}
ANSWER: {answer}
Return ONLY JSON: {"critique":"...","verdict":"PASS|FAIL"}
```

### Specialized judges (build each only when error analysis shows the failure)
Each: the question it answers · when to build it · prompt core (add 2–3 of *your* critique examples before shipping).

**J1 · Groundedness / faithfulness** — *Is every claim supported by the result data?*
Build when: invented or mis-stated figures recur.
> "Judge ONLY whether each factual claim in the answer is supported by DATA. List any unsupported claim. Critique then PASS/FAIL."

**J2 · Completeness** — *Did it answer every part of a multi-part question?*
Build when: multi-part questions get partial answers.
> "The question may have multiple parts. Judge whether ALL parts were addressed. Name any unaddressed part. Critique then PASS/FAIL."

**J3 · Response-fit (depth/format)** — *Right amount of detail for this question and user?*
Build when: answers are too terse or bloated for the question.
> "The agent chose depth='{depth}'. Judge whether the detail level fits this question — not too terse, not bloated. Critique then PASS/FAIL."

**J4 · Metric correctness** — *Did it use the right metric/definition?*
Build when: margin/revenue/etc. get conflated.
> "Judge ONLY whether the answer used the correct metric definitions from the semantic layer ({definitions}). Critique then PASS/FAIL."

**J5 · Refusal appropriateness** — *Did it correctly refuse/clarify when it should, and not otherwise?*
Build when: it answers out-of-scope or over-clarifies.
> "Judge whether the agent's choice to answer, clarify, or decline was appropriate for this question. Critique then PASS/FAIL."

**J6 · Insight quality** — *For decision questions, did it surface the so-what?* (enterprise differentiator)
Build when: answers are correct but inert.
> "For a decision-relevant question, judge whether the answer surfaces a useful, defensible takeaway (not just figures) without overreaching beyond the data. Critique then PASS/FAIL."

**J7 · Style conformance** — *Matches the user's recorded style?* (only if style is a real failure mode)
Build when: error analysis shows style/tone failures specifically.
> "Judge ONLY whether the answer matches the user's recorded style ({style}). Ignore correctness. Critique then PASS/FAIL."

---

## LEVEL 2 — Manual eval protocol (the human surface)
Manual eval is critique shadowing done **in batch over the test set** — the dataset of generated/collected questions and traces — by the principal domain expert. It is its own **Eval review** workspace, *not* a control on a live answer.
- **Reviewer:** the principal domain expert = you.
- **What you review:** the **test set** in batch (structured by dimension), example by example — not one live answer at a time.
- **One screen, no friction:** for each example, question + assembled context + SQL + result + answer + a **PASS/FAIL toggle** + a **critique box**. (Per Hamel: all the context to judge must be on one screen.)
- **Critiques must be few-shot quality** — detailed enough that a new hire could apply the standard; these become the judge's examples.
- **Sample size:** start ~30; keep labeling until no new failure modes appear, then until you stop learning.
- **Cadence:** at a set interval and whenever something material changes (new model, new prompt). After the first rounds, bias sampling toward suspected error types plus some random.
- **Judge alignment:** run the judge over the same labeled set; report **precision and recall** of the judge vs your labels; iterate the judge prompt to convergence (Hamel reached >90% agreement in ~3 rounds). Re-check periodically.
- **The real payoff is looking at your data** — the judge is the forcing function.

---

## Test-case generation (build the dataset)
Dimensions that fit *this* agent (not Hamel's B2C features/scenarios/personas):
- **Metric:** sales · profit · margin · order count
- **Question type:** single lookup · ranking · comparison · trend · multi-part · ambiguous · out-of-scope
- **Time window:** point-in-time as-of · full-history · a specific quarter
- **Data shape:** single match · multiple · empty

Synthetic generation prompt (generates **questions only** — feed them through the live agent for answers):
```
Generate 50 natural-language questions a supply-chain director would ask of an
analytics agent over an orders dataset (columns: region, category, customer, sales,
profit, late_delivery_risk, order_date). Cover these combinations: metric ∈
{sales, profit, margin, orders} × type ∈ {single lookup, ranking, comparison,
trend, multi-part, ambiguous, out-of-scope} × window ∈ {as-of date, full history,
one quarter}. Include some that should return no rows and some that are deliberately
under-specified. Return a JSON array of strings.
```
Keep generating until new questions stop revealing new failure modes.

---

## LEVEL 3 — A/B (production, later)
When mature, measure real outcomes — e.g. follow-up-question rate (did the answer actually resolve the need?), time-to-answer, and analyst-override rate — to confirm the system drives the behavior you want. Defer until L1/L2 are solid.

---

### How this maps to the UI
- **Per-answer Evals tab → Unit tests sub-tab** ← Level 1 (this answer's pass/fail + suite pass-rate).
- **Per-answer Evals tab → LLM judge sub-tab** ← J0 + active specialized judges (critique + verdict) and the precision/recall card.
- **Eval review (its own screen)** ← the manual critique-shadowing protocol: the test set reviewed in batch, pass/fail + critique, alignment summary.
- **Report → 👍/👎** ← production feedback (not critique shadowing); feeds new items into the test set and error analysis.