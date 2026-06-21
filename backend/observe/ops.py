"""System-wide usage aggregation (V2 §5, Tier 3). Percentiles, rates, and trends are
AGGREGATE — they only exist here, never per-answer. Computed over the persisted run
records (cost, latency, model, tokens, error, created_at).
"""
from __future__ import annotations

from typing import List

from store.run_store import RunStore


def _percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 1)


def usage() -> dict:
    runs = RunStore().list(limit=10000)
    n = len(runs)
    costs = [float(r.get("cost") or 0) for r in runs]
    lats = [int(r.get("latencyMs") or 0) for r in runs]
    by_model: dict = {}
    by_day: dict = {}
    errors = 0
    total_tokens = 0
    for r in runs:
        trace = r.get("trace") or []
        toks = trace[0]["toks"] if trace else 0
        total_tokens += toks
        model = r.get("model") or "unknown"
        by_model.setdefault(model, {"tokens": 0, "cost": 0.0, "questions": 0})
        by_model[model]["tokens"] += toks
        by_model[model]["cost"] = round(by_model[model]["cost"] + float(r.get("cost") or 0), 6)
        by_model[model]["questions"] += 1
        day = (r.get("created_at") or "")[:10]
        by_day.setdefault(day, {"day": day, "cost": 0.0, "questions": 0})
        by_day[day]["cost"] = round(by_day[day]["cost"] + float(r.get("cost") or 0), 6)
        by_day[day]["questions"] += 1
        if trace and trace[0].get("error"):
            errors += 1

    days = sorted([d for d in by_day if d])
    return {
        "questions": n,
        "total_cost": round(sum(costs), 4),
        "total_tokens": total_tokens,
        "avg_latency_ms": round(sum(lats) / n) if n else 0,
        "p95_latency_ms": _percentile(lats, 0.95),
        "p99_latency_ms": _percentile(lats, 0.99),
        "error_rate": round(errors / n, 3) if n else 0.0,
        "questions_per_day": round(n / len(days), 1) if days else float(n),
        "cost_trend": [by_day[d] for d in days],
        "token_burn_by_model": by_model,
    }
