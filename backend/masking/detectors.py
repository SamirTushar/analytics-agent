"""PII detectors. Regex-based by default (email/phone + a person-name heuristic) so
the demo doesn't pull the heavy Presidio/spaCy stack. The vault is the contract; a
Presidio analyzer could be dropped in behind this same interface later.
"""
from __future__ import annotations

import re
from typing import List

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\b(?:\+?\d[\d\-\s().]{7,}\d)\b")
# Two+ capitalized words = likely a person name (used to catch names in free text).
NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _strip_dates(text: str) -> str:
    # ISO dates and bare years look like phone numbers to PHONE_RE; remove them first.
    return re.sub(r"\b20\d\d\b", " ", _DATE.sub(" ", text or ""))


def find_emails(text: str) -> List[str]:
    return EMAIL_RE.findall(text or "")


def find_phones(text: str) -> List[str]:
    return PHONE_RE.findall(_strip_dates(text))


def has_pii(text: str) -> bool:
    return bool(EMAIL_RE.search(text or "")) or bool(PHONE_RE.search(_strip_dates(text)))
