"""Apply lap-one fixes to the VERSIONED config (reversible): the tightened system
prompt (answer contract + refusal + grain guard) and the three earned judges
(J1 groundedness, J4 metric/grain, J5 refusal). Idempotent — skips if already active.

Run:  python scripts/apply_lap1.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.prompts import SYS_INSTR  # noqa: E402
from evals.l2.judge_prompts import SEED_JUDGES  # noqa: E402
from store import config_store  # noqa: E402


def main() -> None:
    _, cur = config_store.get_active_prompt()
    if "Grain guard" not in cur:
        v = config_store.save_prompt(SYS_INSTR, "lap-01: answer-contract + refusal + grain guard")
        print(f"system prompt -> v{v} (lap-01 fixes)")
    else:
        print("system prompt already lap-01")

    active = set(config_store.active_judge_ids())
    for jid, prompt in SEED_JUDGES.items():
        if jid not in active:
            v = config_store.save_judge(jid, prompt, "lap-01 earned judge")
            print(f"judge {jid} -> v{v}")
        else:
            print(f"judge {jid} already active")

    print("active judges:", config_store.active_judge_ids())


if __name__ == "__main__":
    main()
