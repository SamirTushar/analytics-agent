"""Export judge-curated fine-tuning data (build-out §4 stage 9 / final-arch §4): keep
the runs the Outcome judge passed, drop the ones it failed, and emit JSONL of
NL→SQL pairs. This is the bridge to the OSS/fine-tune phase — the judge curates the
training set for the primary model (don't fine-tune the judge).

Run:  python scripts/export_finetune.py            # writes data/finetune.jsonl
      python scripts/export_finetune.py --dry-run  # counts only
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402
from store.run_store import RunStore  # noqa: E402

OUT = config.DATA_DIR / "finetune.jsonl"


def main(dry_run: bool) -> None:
    runs = RunStore().list(limit=10000)
    kept, dropped, skipped = [], 0, 0
    for r in runs:
        verdict = (r.get("outcomeV") or {}).get("verdict")
        sql = (r.get("sql") or "").strip()
        if not sql:
            skipped += 1
            continue
        if verdict == "FAIL":
            dropped += 1
            continue
        if verdict != "PASS":   # N/A / unjudged — not curated training data
            skipped += 1
            continue
        kept.append({
            "messages": [
                {"role": "user", "content": r["question"]},
                {"role": "assistant", "content": sql},
            ]
        })

    print(f"kept {len(kept)} (judge PASS) · dropped {dropped} (judge FAIL) · skipped {skipped} (unjudged/no-sql)")
    if dry_run:
        return
    with open(OUT, "w") as f:
        for ex in kept:
            f.write(json.dumps(ex) + "\n")
    print(f"wrote {len(kept)} examples -> {OUT}")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
