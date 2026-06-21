"""Compute lap-one before/after failure rates (measured by the judges + the agent's
refusal/grain mode) and write lap-01-report.md. Provisional — measured by the judges,
not the human; the morning pass validates the judges against your labels.

Run:  python scripts/lap_report.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from store.run_store import RunStore  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "lap-01-report.md"


def _answered_rate(runs, dim):
    rs = [r for r in runs if r.get("genDim") == dim]
    if not rs:
        return None, 0
    answered = sum(1 for r in rs if (r.get("mode") or "answer") == "answer")
    return answered / len(rs), len(rs)


def _fit_fail_rate(runs):
    rs = [r for r in runs if (r.get("mode") or "answer") == "answer" and r.get("fitV")]
    if not rs:
        return None, 0
    fails = sum(1 for r in rs if r["fitV"]["verdict"] == "FAIL")
    return fails / len(rs), len(rs)


def _outcome_fail_by_dim(runs):
    by = defaultdict(lambda: [0, 0])  # dim -> [fails, total-judged]
    for r in runs:
        v = (r.get("outcomeV") or {}).get("verdict")
        if v not in ("PASS", "FAIL"):
            continue
        d = r.get("genDim") or "?"
        by[d][1] += 1
        if v == "FAIL":
            by[d][0] += 1
    return {d: (f / t if t else 0.0, t) for d, (f, t) in by.items()}


def _pct(x):
    return "—" if x is None else f"{x*100:.0f}%"


def main() -> None:
    runs = RunStore().list(limit=5000)
    before = [r for r in runs if r.get("genTag") == "before"]
    after = [r for r in runs if r.get("genTag") == "after"]

    lines = ["# Lap 01 — provisional before/after (measured by the judges)\n"]
    lines.append(f"- before traces: {len(before)} · after traces: {len(after)}")
    lines.append("- Provisional: rates are the judges' / the agent's refusal-mode view, NOT human "
                 "ground truth. Validate the judges against your labels in the morning, then trust the rest.\n")

    lines.append("## The three target failures\n")
    lines.append("| failure mode | before | after | what changed |")
    lines.append("|---|---|---|---|")
    wg_b, nb = _answered_rate(before, "wrong-grain")
    wg_a, na = _answered_rate(after, "wrong-grain")
    lines.append(f"| wrong-grain — % answered below grain | {_pct(wg_b)} ({nb}) | {_pct(wg_a)} ({na}) | grain guard → redirect to region/market |")
    oos_b, ob = _answered_rate(before, "out-of-scope")
    oos_a, oa = _answered_rate(after, "out-of-scope")
    lines.append(f"| over-helpful-refusal — % out-of-scope answered | {_pct(oos_b)} ({ob}) | {_pct(oos_a)} ({oa}) | refusal contract → one-line decline |")
    ot_b, fb = _fit_fail_rate(before)
    ot_a, fa = _fit_fail_rate(after)
    lines.append(f"| over-talk — response-fit FAIL rate (answered) | {_pct(ot_b)} ({fb}) | {_pct(ot_a)} ({fa}) | tightened answer contract + fit judge |")

    lines.append("\n## Outcome-judge failure rate by question-type\n")
    lines.append("| dimension | before | after |")
    lines.append("|---|---|---|")
    fb_by, fa_by = _outcome_fail_by_dim(before), _outcome_fail_by_dim(after)
    for d in sorted(set(fb_by) | set(fa_by)):
        b = fb_by.get(d); a = fa_by.get(d)
        lines.append(f"| {d} | {_pct(b[0]) if b else '—'} ({b[1] if b else 0}) | {_pct(a[0]) if a else '—'} ({a[1] if a else 0}) |")

    lines.append("\n## Notes")
    lines.append("- 'wrong-grain'/'out-of-scope' use the agent's `mode` (answer vs grain/refuse): a lower "
                 "%-answered after the fix means it correctly declined/redirected instead of fabricating.")
    lines.append("- 'over-talk' uses the response-fit judge on answered turns.")
    lines.append("- The morning human pass (cockpit) sets ground truth and validates judge precision/recall.")

    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT}")
    print("\n".join(lines[:18]))


if __name__ == "__main__":
    main()
