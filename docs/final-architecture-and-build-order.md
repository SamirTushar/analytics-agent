# Final Architecture & Build Order — Talk-to-Data Agent · v1.0
*Grounded in your own 9-layer model (last week's "Learning production-grade AI agents" chat) and Hamel's two posts (Your AI Product Needs Evals; Using LLM-as-a-Judge / Critique Shadowing).*

---

## 0. DuckDB, plainly
SQLite for analytics. A SQL database that runs **inside your app** — no server to stand up. It reads CSV/Parquet straight off disk and stores data **columnar**, so "sum sales by region across 180k rows" is fast. It's simply where the agent's generated SQL executes, on your machine. That's the whole story.

---

## 1. The spine: your nine layers, made concrete
Every agent is some configuration of these nine. Here's each one filled in for *this* agent — note where the two layers you asked about (semantic, memory) live, plus masking, the judge, and observability.

| # | Layer | What it is | This agent |
|---|---|---|---|
| 1 | **Model** | which LLM + fallback | Sonnet for NL→SQL & narration; **most-capable model for the judge** (Hamel) |
| 2 | **Prompt / instructions** | system prompt, role, output contract | analyst role; structured JSON out (sql + plan) |
| 3 | **Context** | what enters the window each turn | **the semantic layer** (§2) + retrieved schema + few-shot good pairs |
| 4 | **Tools** | what it can *do* | run SQL on DuckDB; render HTML page; (later) deck export |
| 5 | **Memory** | short vs long term | **three-layer memory** (§3) |
| 6 | **Loop / control flow** | workflow vs agent | v1 is a fixed workflow (plan→run→answer); agent-loop comes with the self-healing product |
| 7 | **Evals** | how you know it works | **Critique Shadowing + 3 levels** (§4) |
| 8 | **Observability** | trace every step | OTel spans + the Eval Theater screen (§5–6) |
| 9 | **Guardrails / HITL** | input/output safety | **PII masking = schema-only exposure** (§5); SQL allow-listing |

---

## 2. The semantic layer (what you learned — what it actually is)
A **defined model that sits between natural language and raw SQL**: your entities, metrics, dimensions, allowed joins, and business-term synonyms. It's the difference between the model *guessing* SQL and the model *assembling* SQL from definitions you control.

Why it matters:
- **"Margin" always means `profit/sales`.** "Late orders" always means `late_delivery_risk = 1`. Defined once, never re-guessed → consistent, trustworthy numbers.
- **No invented joins.** The agent can only traverse relationships you've declared.
- It's your **supply-chain ontology** in practice (the SCOR/SDSIM direction you explored — a semantic graph of Process/Metric/Practice/Entity).

Build it dumb first: a YAML/dict glossary (`term → column/expression`) + a metrics dictionary + a join map. Grow toward a real semantic model (Cube / dbt-semantic-layer style) only when the dict can't express what you need. This is Layer 3 done right, and it's the single biggest lever on answer trust.

---

## 3. The memory layer (three layers, not one)
1. **Short-term** — the current conversation. Powers follow-ups ("now break that by category"). Build: a session array of prior Q→A passed into context.
2. **Working** — live state of the world. For this agent it's the current DuckDB snapshot; for the self-healing product it's the simulator's live supply-chain state.
3. **Long-term** — what accumulates across sessions: validated NL→SQL pairs, learned term mappings, user preferences. The advanced form is the "GBrain" pattern you saw — **vector search + reciprocal-rank-fusion + a graph**. Build dumb first (a saved table of good pairs you retrieve by similarity); add vectors/graph only when keyword retrieval visibly fails.

> Discipline: short-term and a saved-pairs table get you 90% of the value. Don't build the vector+graph cathedral until the dumb version breaks.

---

## 4. The eval system — Hamel's way (the big correction)
Not a style judge. The spine is **Critique Shadowing**, and the primary judge answers one question: **"Did the AI achieve the desired outcome?"** — pass/fail + a written critique. The seven steps:

1. **Find the principal domain expert.** One person whose judgment defines "good." For this project, **that's you** — supply-chain depth is exactly the qualification. One expert, not a committee (consistency).
2. **Create a dataset.** Diverse, covering real interaction types. Structure by dimensions that fit *this* use case — e.g. **metric × question-type × time-window** (not Hamel's B2C features/scenarios/personas; that taxonomy isn't universal). Use real + synthetic; the LLM generates the *user questions only*, not the answers. Keep going until no new failure modes appear (~start at 30).
3. **You make binary pass/fail judgments with critiques.** No 1–5 scales — they're unactionable and usually don't correlate with what matters. The **critique is the asset**: detailed enough that a new hire could apply it, because it becomes the judge's few-shot example.
4. **Fix obvious errors** you find while reviewing (this is where L1 assertions catch pervasive bugs), then re-review.
5. **Build the LLM judge iteratively.** Seed its prompt with *your* critiques as few-shot examples; the judge writes a critique **then** a pass/fail. Iterate the prompt until it converges with your judgments — Hamel hit >90% agreement in three rounds. **Measure precision and recall separately** (raw agreement misleads when failures are imbalanced).
6. **Error analysis.** Run the judge on unseen data; compute **failure rates by dimension** (which metric / question-type / window fails most); classify failures by root cause; fix; write a test for each fix.
7. **Specialized judges only if needed.** If error analysis shows, say, citation or *style* is a recurring failure, build a targeted judge for it. **This is the only place a style judge belongs — secondary, and earned by data.**

Two things to carry:
- **The value is looking at your data**; the judge is the forcing function that makes you do it.
- **Don't fine-tune the judge.** Instead, use the judge to *curate fine-tuning data for the primary model* — drop bad examples, keep judge-approved ones, use critiques to synthesize better outputs. That's the bridge to your OSS/fine-tune phase.

And the three levels still hold underneath: **L1** code assertions (every change) → **L2** human + this judge (cadence) → **L3** A/B in production (when mature).

---

## 5. Masking + observability (guardrails + the screen)
- **Masking = schema-only / PII-safe exposure** — your own past principle. Mask before the model, unmask before the user. Bonus: because masking happens *before* the model call, the trace content is already PII-safe, so **the live trace is broadcast-safe** — masking and "show everything" are the same move.
- **Observability** = OTel spans (`invoke_agent → chat → execute_tool`) feeding the **Eval Theater** screen — the thing people watch.

---

## 6. The screens (designed now, not deferred)
- **Eval Theater (left rail):** the live pipeline — semantic resolve → memory → mask → plan(NL→SQL) → execute → L1 assertions → answer → **Outcome judge (critique + pass/fail)** → trace waterfall (real latencies + tokens). The signature screen.
- **Personal page (right):** the answer rendered as its own shareable page (chart + table + summary + as-of badge + quality panel).
- **Later, earned by the work:** an **Error-Analysis dashboard** (failure rate by dimension — straight from Step 6), a **semantic-model editor**, and a **memory browser**.

---

## 7. Build order — start dumb, add each layer when you hit its limit
This is the sequence. Each step names the **limit that triggers the next**.

| v | Build | The limit that forces it |
|---|---|---|
| **v1** | Dumbest end-to-end: NL→SQL on DuckDB → one answer → a visible trace | (start here) |
| **v2** | **Semantic layer** (glossary + metrics dict) | the agent invents joins / defines "margin" three different ways |
| **v3** | **L1 assertions + masking** | it returns invalid SQL, or a customer email shows up in a trace |
| **v4** | **Critique Shadowing → Outcome judge** | you genuinely can't tell if the answers are *good* ← the heart |
| **v5** | **Memory** (session + saved pairs) | follow-ups ("now by category") fall apart |
| **v6** | **Error-analysis dashboard + specialized judges** (incl. style, if earned) | you know it fails but not *where* |
| **v7** | **Point-in-time + deck export**, then OSS/fine-tune on judge-curated data | you want it cheaper / want the behavior baked in |

Ship v1 today. Don't skip ahead — each layer is cheap to add *once you've felt why you need it*, and expensive to debug if bolted on blind.

---

## 8. Palette — Anthropic's register (replaces the cockpit)
Warm paper and ink, a single clay signature used with restraint, a cool slate reserved for the *machine* layer (judge/trace) so it reads as instrument, not landing page. Functional colors stay warm and muted.

```
--paper   #F1EDE4   warm bone background
--card    #FBFAF6   raised surfaces
--ink     #211E1A   primary text (warm near-black)
--muted   #6E675C   secondary / labels
--line    #E2DCD0   hairlines
--clay    #C15F3C   signature / active (used sparingly)
--slate   #4F5D75   machine layer: judge + trace
--sage    #5E7152   pass
--wine    #7E3B40   fail
type: Newsreader (serif, headings, restrained) · Hanken Grotesk (UI) · JetBrains Mono (data/SQL/trace)
```
Applied in the updated artifact (eval-theater v2).

---

## Sources
- Hamel Husain, *Your AI Product Needs Evals* (hamel.dev/blog/posts/evals) — the three levels.
- Hamel Husain, *Using LLM-as-a-Judge / Critique Shadowing* (hamel.dev/blog/posts/llm-judge) — the seven-step judge process, pass/fail + critique, precision/recall, "the value is looking at your data."
- Your "Learning production-grade AI agents" chat — the nine-layer architecture and three-layer memory.