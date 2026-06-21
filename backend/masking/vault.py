"""Reversible PII vault (per-turn). The principle (from the spec): mask before the
model, unmask before the user. SQL runs on REAL data in DuckDB — the tool, not the
model, touches PII; then result labels that are PII are tokenized before they enter
the narrate prompt, and the model's output is unmasked for display. Because masking
happens before the model call, the trace content is already PII-safe.
"""
from __future__ import annotations

import re
from typing import Dict, List

from masking import detectors


class Vault:
    def __init__(self, kind: str = "CUSTOMER"):
        self.kind = kind
        self._fwd: Dict[str, str] = {}   # real value -> token
        self._rev: Dict[str, str] = {}   # token -> real value
        self._n = 0

    @property
    def values(self) -> List[str]:
        return list(self._fwd.keys())

    def tokenize(self, value: str) -> str:
        """Return a stable token for a real value (same value -> same token)."""
        value = str(value)
        if value in self._fwd:
            return self._fwd[value]
        self._n += 1
        token = "{{%s_%d}}" % (self.kind, self._n)
        self._fwd[value] = token
        self._rev[token] = value
        return token

    def mask_text(self, text: str) -> str:
        """Tokenize any already-known values plus any emails found in free text."""
        out = text or ""
        for real, token in self._fwd.items():
            out = out.replace(real, token)
        for email in detectors.find_emails(out):
            out = out.replace(email, self.tokenize(email))
        return out

    def unmask(self, text: str) -> str:
        out = text or ""
        for token, real in self._rev.items():
            out = out.replace(token, real)
        return out

    def has_leftover_tokens(self, text: str) -> bool:
        return bool(re.search(r"\{\{[A-Z]+_\d+\}\}", text or ""))
