"""Token estimation for the budget meter. A heuristic (~4 chars/token) is used so
the Context tab can show a budget bar without an API round-trip per block; it is a
display estimate, not billing-accurate. Swap for messages.count_tokens if exactness
is ever needed.
"""
from __future__ import annotations


def estimate(text: str) -> int:
    if not text:
        return 0
    return max(1, round(len(text) / 4))
