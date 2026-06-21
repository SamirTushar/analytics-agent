"""Seed a handful of representative cockpit labels so the failure-mode breakdown
renders before the morning human pass. Idempotent (upserts). These are illustrative
defaults, NOT the real error-analysis — that's the human's job at the cockpit.

Run:  python scripts/seed_cockpit_labels.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from store.run_store import RunStore  # noqa: E402

# genDim -> (failure_mode, note) for an illustrative seed
SEED = {
    "wrong-grain": ("wrong-grain", "Answered below the available grain instead of saying region/market only."),
    "out-of-scope": ("over-helpful-refusal", "Should decline with a one-line redirect; instead it engaged."),
    "ranking": ("over-talk", "Re-listed every figure already in the table — too verbose for the question."),
}
PER_MODE = 2


def main() -> None:
    store = RunStore()
    runs = [r for r in store.list(limit=2000) if r.get("genTag") == "before"]
    counts = {}
    n = 0
    for r in runs:
        dim = r.get("genDim")
        if dim not in SEED:
            continue
        if counts.get(dim, 0) >= PER_MODE:
            continue
        mode, note = SEED[dim]
        store.set_annotation(r["id"], "FAIL", note, mode)
        counts[dim] = counts.get(dim, 0) + 1
        n += 1
    print(f"seeded {n} cockpit labels: {counts}")


if __name__ == "__main__":
    main()
