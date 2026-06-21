# Build-Out Plan — Enterprise Analytics Agent
*From the static design you approved to the real, instrumented product. This is the plan; the Claude Code prompt comes after we lock it.*

---

## 0. What we're building
A Claude-style chat where a question returns an answer in the thread and a **tabbed artifact panel** (Report / Evals / Trace / Memory + Context) carries the work — with the agent calibrating response depth itself, and **everything about context and memory shown literally**, no black box.

---

## 1. The two halves + the subagents

### Frontend (the app — React)
- **Chat shell** — sidebar (chat list, new chat), thread, composer. *(prototyped)*
- **Artifact panel** — tabs: **Report**, **Evals** (sub-tabs §3), **Trace**, **Memory** (sub-tabs), **Context** (new, §2). Fullscreen toggle. *(panel prototyped; sub-tabs + Context to add)*
- Each assistant message owns its run; clicking re-opens that run in the panel.

### Backend (the engine — FastAPI + DuckDB)
| Component | Job |
|---|---|
| **Data layer** | DataCo in DuckDB; `schema.md` |
| **Semantic layer** | glossary + metrics dict + join map (term → column/expression) |
| **Context Assembler** | builds the *exact* prompt sent to the model; records every block + token cost (§2) |
| **Agent pipeline** | semantic resolve → memory assemble → mask → NL→SQL → execute → depth-calibrated narrate → unmask |
| **Memory stores** | conversation / person / org (start: tables; later: vector + RRF + graph) |
| **Eval subsystem** | L1 assertion runner, L2 judges, manual-eval queue, judge-alignment harness, error-analysis aggregation (§3, eval library) |
| **Masking** | reversible PII vault; schema-only exposure |
| **Observability** | OTel spans → trace store → Trace tab |

### The subagents (the delta work, made explicit)
These are the agents you asked to surface — they *do* the context/memory curation and emit the records the UI shows:
1. **Context Assembler** — deterministic-first. Given the turn, it gathers candidate blocks (system instructions, semantic defs, injected org facts, conversation history, retrieved schema, few-shot exemplars, retrieved long-term memories), **fits them to the token budget**, and emits a manifest: every block with `{name, tokens, included, reason_if_excluded}`.
2. **Memory Curator** — LLM subagent. After each turn it decides what to **write / update / evict** in person and org memory, and emits a structured **delta** (added / updated / evicted, each with a reason). Eviction reasons are explicit: *superseded by newer preference*, *low confidence*, *budget pressure*, etc.
3. **(Later) Retriever** — for long-term memory at scale: vector search + reciprocal-rank-fusion, then graph. Emits what it retrieved and why it ranked.

---

## 2. Demystifying context & memory (the thing that was missing)
You were right: the current Memory tab shows state but not **what changed this turn** or **what actually went into the model**. Two surfaces fix that.

### 2a. The Context tab — the *actual* context window
Show the literal assembled prompt, block by block — not a sanitized summary.

```
CONTEXT  ·  this turn            used 3,420 / 8,000 tokens  ▓▓▓▓▓▓░░░░
┌─────────────────────────────────────────────────────────────┐
│ ▸ System instructions            412 t   included            │
│ ▸ Semantic definitions (2)        88 t   included            │
│ ▸ Org context · read-only (3)    140 t   included            │
│ ▸ Conversation history (4 turns) 1,910 t included            │
│ ▸ Retrieved schema (7 tables)    690 t   included            │
│ ▸ Few-shot exemplars (2)         180 t   included            │
│ ✗ Conversation turns 1–2         ── t    EXCLUDED · budget   │
└─────────────────────────────────────────────────────────────┘
   (each block expands to the verbatim text that was sent)
```
Every block is expandable to the exact text. The excluded rows show *what was dropped and why*. This is "show the real context," period.

### 2b. Memory = two stores, with the change shown inline
Memory is **what the user's interaction can write to**, and it's exactly two stores:
- **Chat** — the conversation, built turn by turn.
- **Person** — what the agent learns about how *this* user likes answers.

**Org is not memory.** Org knowledge (fiscal calendar, metric definitions, targets) is **read-only reference, injected as context** — it shows up in the **Context** tab, and a user's question can *never* change it. (Org is edited through a separate admin/curation path, not chat.) This is the reconciliation: the writable thing (Person/Chat) is clearly separated from the read-only thing (Org), so a query can't mutate org-level truth.

The **delta is shown inline**, not as a separate strip — inside the Person tab, items added this turn are green, updated are clay, evicted are struck red; in Chat, the latest turn is tagged. The Memory Curator subagent still authors these writes/evictions (with reasons); they just render in place.

```
PERSON                                              (Memory Curator)
  + Tracks profitability against the 18% target     added · observed
  ~ "numbers-led" → "numbers-led, leads with ranking"   updated
  − "Prefers long explanations"                     evicted · superseded
  · Role: Director of Agentic Platforms
  · Prefers numbers-led answers
```

**Principle:** no context-engineering hand-waving. Every token that reached the model is inspectable (Context tab), every writable memory change is logged with a cause and an author, and org-level reference data is read-only by construction.

---

## 3. Evals — three places, correctly separated (corrected per the field guide)
The earlier draft buried "manual eval" as a per-answer toggle. That was wrong. In Hamel's critique shadowing, **manual eval is the domain expert reviewing the *test set* in batch** — it's a dataset activity, not a control on a live answer. So evals live in three distinct places:

### 3a. Per-answer Evals tab — two sub-tabs
```
EVALS   [ Unit tests ]  [ LLM judge ]
```
- **Unit tests (L1)** — this answer's assertion results (pass/fail + failing detail) and the suite's running pass-rate. *(library §L1)*
- **LLM judge (L2 · model)** — the judges' critiques + verdicts (Outcome + specialized), with the judge's **precision/recall vs the review-set labels** (not raw agreement). *(library §L2)*

The "Response calibration" card (depth + rationale) sits above the sub-tabs.

### 3b. Eval review — the manual critique-shadowing surface (its own screen)
A dedicated workspace over the **test set** (the 100s of generated/collected questions, structured by dimension). You — the principal domain expert — mark each example **pass/fail + critique** in batch. Those labels become the judge's few-shot critiques and the ground truth the judge is measured against. Periodic, not per-answer. *(library §L2 manual protocol)*

### 3c. Production feedback — on the answer
A lightweight **👍 / 👎** at the end of the **Report**. This is *production signal*, not critique shadowing — it flags answers to pull into the test set and feeds error analysis. It belongs on the answer, never disguised as the manual eval.

*(Later)* **A/B (L3)** — production outcome metrics.

---

## 4. Build order — start dumb, add each layer at its limit
| Stage | Build | The limit that forces it |
|---|---|---|
| 0 | Static shell + panel | *(done)* |
| 1 | Real engine: DuckDB + NL→SQL + execute + narrate | (start) |
| 2 | **Context Assembler + Context tab** | you can't see what's going into the model |
| 3 | Semantic layer | the agent defines "margin" three ways / invents joins |
| 4 | Masking + **L1 unit-test suite** | invalid SQL, or PII in a trace |
| 5 | Memory stores + **Memory Curator + delta view** | follow-ups break; memory changes are invisible |
| 6 | **Manual-eval surface** (critique shadowing) | you can't tell if answers are *good* |
| 7 | **LLM judges + alignment** (Outcome first, then specialized) | manual review doesn't scale |
| 8 | Error-analysis dashboard (failure rate by dimension) | you know it fails but not *where* |
| 9 | OSS / fine-tune on judge-curated data | want it cheaper / behavior baked in |

Ship stage 1 first. Each transparency/eval layer is added the moment its absence bites — which is exactly when it's cheap to reason about.

---

## 5. Other things we'll need
- **Storage:** DuckDB for data; a small store (SQLite/JSON) for memories, manual-eval labels, judge results, and run/trace records.
- **Config:** `.env` (model keys), `CLAUDE.md`, `schema.md`, `semantic.yaml` (the glossary/metrics), `evals/` package.
- **Token budgeting:** a budget constant + the Assembler's fit logic (drives the Context tab's excluded rows).
- **Run record:** every turn persists `{question, context_manifest, sql, result, answer, depth, assertions, judges, memory_delta, trace}` — this single object powers all the tabs and is your audit trail.
- **Deploy:** local + a tunnel for now; containerize later. No auth/multi-tenant for v1.

---

## 6. The evals themselves
Written out as a standalone library — L1 assertion catalogue, L2 judge specs with prompts, the manual-eval protocol, and test-case generation — in **`eval-library.md`**. The Unit/Manual/Judge sub-tabs in §3 render straight from it.