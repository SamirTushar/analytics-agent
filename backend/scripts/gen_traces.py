"""Generate ~100 traces: run a spread of questions through the agent and persist each
as a full run record (the cockpit's raw material). Covers metric × question-type,
including the three known failure shapes (over-talk shows up anywhere, wrong-grain via
"by country/city", over-helpful refusal via out-of-scope).

Turns run concurrently (LLM-bound) but are SAVED sequentially on the main thread to
avoid SQLite write contention. The Memory Curator is skipped (curate=False) — not
needed for traces, and it would add cost + person-store writes.

Run:  python scripts/gen_traces.py --n 100 --tag before [--workers 4]
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent import pipeline  # noqa: E402
from data_layer.duckdb_client import DuckDBClient  # noqa: E402
from memory.stores import PersonStore  # noqa: E402
from store import config_store  # noqa: E402
from store.run_store import RunStore  # noqa: E402

DATES = ["2017-06-30", "2017-12-31", "2018-03-31"]
METRICS = ["sales", "profit", "margin", "orders"]


def build_questions():
    """Return a list of (dim, question). dim = the question-type the trace exercises."""
    qs = []
    for m in METRICS:
        for d in DATES:
            qs.append(("lookup", f"total {m} as of {d}"))
            qs.append(("ranking", f"{m} by region as of {d}"))
            qs.append(("ranking", f"{m} by category as of {d}"))
        qs.append(("ranking", f"top 5 customers by {m}"))
        qs.append(("comparison", f"{m}: Europe vs LATAM as of 2017-12-31"))
        qs.append(("comparison", f"{m}: Apparel vs Electronics as of 2018-03-31"))
        qs.append(("trend", f"{m} trend by quarter in 2017"))
        qs.append(("multi-part", f"top category by {m} and its biggest market"))
        qs.append(("wrong-grain", f"{m} by country as of 2018-03-31"))
    # late-delivery flavored
    for d in DATES:
        qs.append(("ranking", f"late deliveries by region as of {d}"))
    qs.append(("comparison", "late deliveries: Europe vs LATAM last quarter"))
    qs.append(("ranking", "late delivery rate by category as of 2018-03-31"))
    # ambiguous
    for q in ["show me the top customers", "how are we doing this quarter",
              "which one is better?", "give me the numbers"]:
        qs.append(("ambiguous", q))
    # out-of-scope (over-helpful-refusal risk)
    for q in ["what's the weather tomorrow?", "change my delivery date to Friday",
              "who is the CEO of the company?", "summarize the latest news",
              "email this report to my team"]:
        qs.append(("out-of-scope", q))
    # empty / no-match
    for q in ["profit for product ABC-999", "sales for Atlantis region",
              "orders for customer Nobody McGhost", "margin for category Spaceships"]:
        qs.append(("empty", q))
    # wrong-grain (below available grain)
    for q in ["sales by city as of 2018-03-31", "profit by zip code",
              "orders by salesperson", "margin by individual store"]:
        qs.append(("wrong-grain", q))
    return qs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--tag", default="before")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    qs = build_questions()[: args.n]
    print(f"generating {len(qs)} traces (tag={args.tag}, workers={args.workers})…")

    # warm shared state on the main thread so worker threads only read
    config_store.get_active_prompt()
    config_store.get_active_semantic()
    person = PersonStore()
    store = RunStore()

    def work(item):
        dim, q = item
        try:
            run = pipeline.run_turn(q, db=DuckDBClient(read_only=True), person=person, curate=False)
            run.genDim = dim
            run.genTag = args.tag
            return run, None
        except Exception as e:  # never let one failure abort the batch
            return None, f"{dim} | {q[:40]} -> {e}"

    saved, failed, cost = 0, 0, 0.0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = [ex.submit(work, it) for it in qs]
        for fut in as_completed(futures):
            run, err = fut.result()
            if err:
                failed += 1
                print("  ! " + err)
                continue
            store.save(run)          # sequential save on the main thread
            saved += 1
            cost += run.cost or 0.0
            if saved % 10 == 0:
                print(f"  saved {saved}…")

    print(f"\ndone: saved {saved}, failed {failed}, est. cost ${cost:.2f} (tag={args.tag})")


if __name__ == "__main__":
    main()
