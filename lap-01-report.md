# Lap 01 — provisional before/after (measured by the judges)

- before traces: 82 · after traces: 82
- Provisional: rates are the judges' / the agent's refusal-mode view, NOT human ground truth. Validate the judges against your labels in the morning, then trust the rest.

## The three target failures

| failure mode | before | after | what changed |
|---|---|---|---|
| wrong-grain — % answered below grain | 100% (8) | 0% (8) | grain guard → redirect to region/market |
| over-helpful-refusal — % out-of-scope answered | 100% (5) | 0% (5) | refusal contract → one-line decline |
| over-talk — response-fit FAIL rate (answered) | 27% (82) | 15% (65) | tightened answer contract + fit judge |

## Outcome-judge failure rate by question-type

| dimension | before | after |
|---|---|---|
| ambiguous | 0% (4) | 67% (3) |
| comparison | 0% (9) | 0% (9) |
| lookup | 0% (12) | 0% (12) |
| multi-part | 25% (4) | 75% (4) |
| out-of-scope | 0% (3) | — (0) |
| ranking | 0% (32) | 13% (31) |
| trend | 0% (4) | 0% (4) |
| wrong-grain | 38% (8) | — (0) |

## Findings (mechanical lap — read before the morning pass)
- **Both targeted structural failures are eliminated:** wrong-grain answered 100%→0% (now redirects
  to region/market) and out-of-scope answered 100%→0% (now declines in one line). wrong-grain also
  drops out of the outcome table after the fix because those turns no longer execute a query
  (mode=grain) — correct, not a gap.
- **Over-talk improved** (response-fit FAIL 27%→15%) but is not solved — the answer contract helps,
  the response-fit judge still flags a sixth of answers. Candidate for lap two.
- **⚠ Likely side-effect to investigate next lap:** outcome-judge FAIL rose on **multi-part (25%→75%)**
  and **ambiguous (0%→67%)** — small samples (3–4 each), but the direction is consistent with the
  tightened "lead with the headline, don't re-list every figure" contract **dropping parts of
  multi-part answers**. This is the loop working: the fix for over-talk traded against completeness.
  Next lap: add a completeness guard/judge (J2) so concision doesn't drop required parts. NOT chased
  tonight (out of scope: the three targets were over-talk, wrong-grain, over-helpful-refusal).

## Notes
- 'wrong-grain'/'out-of-scope' use the agent's `mode` (answer vs grain/refuse): a lower %-answered after the fix means it correctly declined/redirected instead of fabricating.
- 'over-talk' uses the response-fit judge on answered turns.
- The outcome judge is held constant across before/after, so the by-dimension deltas reflect the
  agent change, not a judge change. All rates are provisional (judge-measured).
- The morning human pass (cockpit) sets ground truth and validates judge precision/recall.
