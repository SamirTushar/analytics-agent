# DECISIONS — overnight build (Error-Analysis Cockpit + Lap One)

Autonomous run. Defaults taken without asking, per the kickoff's "take the most reasonable
default and keep going" rule. Each entry: decision · why.

## Run-wide
- **Trace volume = 100** per lap (`gen_traces.py --n`, default 100). Two laps (before/after) ⇒ ~200 full
  runs. Each run = NL→SQL + narrate + judges (curator skipped). Expect a few hundred Sonnet calls and
  real cost/time; this is the point of an overnight run. Configurable to cut cost.
- **Concurrency = 4 worker threads** for trace generation, but **run records are saved sequentially on
  the main thread** — avoids SQLite write contention while still bounding wall-clock.
- **Curator skipped during bulk trace-gen** (`run_turn(..., curate=False)`): the Memory Curator's LLM
  call + person-store writes aren't needed for traces and would add cost + write contention. Judges
  still run (their verdicts are needed to measure failure rates).
- **Screenshots replaced by JSON/curl evidence + `npm run build` success + inline-rendered SVG.** No
  browser is reliably available to an unattended run; visual screenshots are the morning step.
- **Eval-library writes are versioned + reversible** via the existing `store/config_store.py`
  (prompt/semantic/judge versions) and `review_cases` — no new persistence layer.

## Schema / model
- **Run annotations** (cockpit pass/fail + note + failure-mode) live in a new `run_annotations` table
  keyed by `run_id` — separate from `manual_labels` (which is keyed to the seed review-set case ids).
- **RunRecord gains optional fields** `genDim`, `genTag`, `judges[]` — all defaulted, backward-compatible
  with the existing frontend (which reads them defensively).
- **Specialized judges run via a generic runner** keyed on *active* `judge_prompt_versions`: a judge
  executes iff it has an active prompt row. outcome/fit keep their named RunRecord fields; J1/J4/J5 and
  any cockpit-scaffolded judge land in `RunRecord.judges[]`. This is what makes M4's "make this an eval"
  immediately wire a new judge into the suite.

## UI
- **Cockpit = a new "Traces" sidebar view** (extends the Eval-review pattern + palette). The existing
  "Eval review" (the seed test set) is left as-is.
- **Failure-mode tags** = enum {over-talk, wrong-grain, over-helpful-refusal, other} + a free-text note.
  The three named modes are the ones in scope tonight; "other" + note keeps open-coding possible.

## Lap-one fixes (M5a)
- **Grain guard / refusal** implemented via a `Plan.mode` field (`answer | refuse | grain`): the NL→SQL
  step sets `mode` + empty `sql` when the ask is out-of-scope or requests a dimension not in the schema
  (e.g. "by country" — only region/market exist); the pipeline then skips execution and narrates a clean
  one-line redirect (no data dump, no invented grain). Keeps the fix prompt-driven + one small pipeline
  branch rather than a brittle keyword list.

## (Log any milestone failures + the last good commit here as the run proceeds.)
