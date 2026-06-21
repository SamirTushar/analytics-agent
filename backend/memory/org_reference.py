"""Org reference = READ-ONLY context (build-out-plan §2). Fiscal calendar, metric
definitions, currency, the PII rule. A user's question can never write to it — the
store raises on write by construction. It is injected as context (Context tab),
never as writable memory.
"""
from __future__ import annotations

from typing import List

ORG_FACTS: List[str] = [
    "Fiscal year ends 31 March; quarters are Apr–Jun, Jul–Sep, Oct–Dec, Jan–Mar.",
    "Margin = profit ÷ sales. Company gross-margin target is 18%.",
    "Reporting currency is USD.",
    '"Late delivery" means late_delivery_risk = 1.',
    "Europe is historically the largest market; Africa is an emerging market.",
]


class OrgStore:
    """Read-only by construction. Org knowledge is edited via a separate admin path,
    never through a chat turn."""

    def facts(self) -> List[str]:
        return list(ORG_FACTS)

    def write(self, *args, **kwargs):
        raise RuntimeError("Org memory is read-only; a user query cannot modify org reference data.")

    # alias so any write-shaped call is blocked
    add = update = evict = write
