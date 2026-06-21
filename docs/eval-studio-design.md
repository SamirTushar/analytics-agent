# Eval Studio — Expert Review & Eval Curation
*A second, separate product. It is **not** the analytics chat — different users (internal domain experts, not customers), different UI, different data lifecycle. It sits behind the product as the eval-ops backend.*

---

## 1. Two products, one flywheel
```
   ┌──────────────────────┐        logs every interaction         ┌──────────────────────┐
   │  ANALYTICS CHAT       │  ───  question · context · SQL ·  ──▶ │  EVAL STUDIO          │
   │  (customer-facing)    │       result · answer · judges ·      │  (internal experts)   │
   │  · per-answer evals   │       trace · production 👍/👎        │  · review queue       │
   │  · production 👍/👎    │ ◀───  hardened judges + assertions ── │  · label + critique   │
   └──────────────────────┘        promoted from the library       │  · GATED promotion    │
                                                                    └──────────────────────┘
```
Product A produces usage and a weak production signal (👍/👎). Eval Studio turns that into a **curated, versioned eval library** — and only the good stuff gets in. The library then hardens Product A's judges and assertions. Closed loop.

---

## 2. What it's for
Turn raw production usage into a **trustworthy, growing eval library**, with quality control so the library only ever gets *better* — never noisier — as more experts contribute.

---

## 3. Log everything (full visibility)
Every interaction is persisted as a complete, replayable record:
> `question · assembled context (the exact blocks) · SQL · result · answer · depth + rationale · L1 assertions · judge verdicts · trace · masking record · production 👍/👎`

**The review queue** isn't a firehose — it's prioritized so expert time goes where it matters:
- production **👎** answers first,
- **judge ↔ production disagreement** (judge said PASS, user said 👎),
- **low judge confidence / borderline** cases,
- **uncovered dimensions** (a metric × question-type × window combo with few labels),
- plus a **random sample** (so you don't only see suspected failures).

Each item opens with the whole record on one screen (Hamel's one-screen rule).

## 4. The expert review surface
- **Binary** judgment (pass/fail) — the like/dislike — plus a **comment/critique where needed**.
- One screen, no friction; multiple reviewers supported.
- Output is a **candidate annotation**, *not yet a library entry*. This is the key move: review and promotion are separate steps.

---

## 5. The promotion gates — only good evals pass
A candidate annotation must clear these before it enters the library. This is the answer to "not every change is good just because an expert made it."

1. **Critique-quality bar.** A critique must be specific, reference the data or the rule it relies on, and be detailed enough to serve as a few-shot example. Auto-checks (non-trivial, cites a value/rule, not just "looks wrong") plus spot review; weak critiques bounce back.
2. **Principal-expert anchor.** Per Hamel, *one* principal domain expert defines "good." Other reviewers' labels are **candidates**; the principal expert (or a delegated senior reviewer) **approves** promotion. Contributions are not auto-merged just because a credentialed person made them.
3. **Inter-annotator agreement.** Sample items get **≥2 reviewers**. High agreement → eligible. Disagreement → an **adjudication queue**, never a silent add. (Track Cohen's κ over time as a health metric.)
4. **Consistency / criteria-drift check.** A new label that **conflicts with accepted labels on similar items** is flagged. Maybe the standard genuinely evolved (criteria drift is real — Shankar et al.), maybe the label is wrong; either way it's **reconciled, not auto-applied**.
5. **Calibration via a gold set.** Reviewers periodically label **held-out gold items** with known verdicts. Low agreement with gold lowers a reviewer's auto-promote weight and routes their candidates through extra review.
6. **Dedup & coverage.** A near-duplicate of an existing eval is **merged or skipped** — the library shouldn't bloat. Candidates that add a **new failure mode or fill a coverage gap** are prioritized.
7. **Judge-alignment regression gate (the strongest automated check).** Before a batch is promoted, re-run **judge alignment on the held-out gold set with the candidates included as few-shot**. If **precision/recall drops**, the batch is rejected or quarantined. A good-*looking* eval that actually **degrades the judge** does not get in.

Only after clearing the relevant gates does a candidate become a library entry.

---

## 6. The library as a versioned asset
- **Candidate → staged → promoted.** Promotion is an explicit, logged, **reversible** action.
- The library is **versioned**; a bad batch can be **rolled back**.
- Every promoted eval carries **provenance**: who labeled it, who approved it, when, why, and which gates it passed.
- The library is the single source of truth for: the **test set** (manual review), the **judge few-shot critiques**, and the seeds for **new L1 assertions**.

## 7. What flows back into the product
- Promoted **pass/fail + critique** examples → the **test set** and the **judge's few-shot prompt** → recompute judge precision/recall.
- A failure mode that's deterministic and recurring → **codify it as a new L1 assertion** (cheaper than a judge).
- Coverage gaps surfaced by the queue → **new synthetic test-case generation** to fill them.

## 8. Roles
- **Principal domain expert** — sets the standard; final approver; owns the gold set. (You.)
- **Reviewers** — contribute candidate labels + critiques; calibrated against gold.
- **Eval engineer / admin** — runs the gates, manages library versions and promotion, maintains the semantic layer and org reference.

---

## Boundary (say it plainly)
Eval Studio is a **separate internal product**, not a feature of the analytics chat. Different audience, different UI, different lifecycle. The chat is for customers asking questions; Eval Studio is for experts making the evals trustworthy. They're joined only by the data flywheel: logs out of the product, hardened evals back in.