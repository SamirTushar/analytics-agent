"""Anthropic API wrapper. Two call shapes:
- structured(): forces a JSON schema via messages.parse() and returns a validated
  Pydantic object (used for NL->SQL and, later, judge verdicts). No prefill (removed
  on Sonnet 4.6); structured outputs are the supported way to constrain shape.
- text(): a plain text completion (used for narration).

Both return (value, input_tokens, output_tokens) so the tracer can record real
token counts per span.
"""
from __future__ import annotations

from typing import Tuple, Type, TypeVar

import anthropic
from pydantic import BaseModel

from app import config

T = TypeVar("T", bound=BaseModel)

_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY or None)
    return _client


def structured(system: str, user: str, schema: Type[T],
               model: str = None, max_tokens: int = 1024) -> Tuple[T, int, int]:
    model = model or config.MODEL_AGENT
    resp = client().messages.parse(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=schema,
    )
    usage = resp.usage
    return resp.parsed_output, usage.input_tokens, usage.output_tokens


def text(system: str, user: str, model: str = None, max_tokens: int = 1024) -> Tuple[str, int, int]:
    model = model or config.MODEL_AGENT
    resp = client().messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    out = "".join(b.text for b in resp.content if b.type == "text").strip()
    usage = resp.usage
    return out, usage.input_tokens, usage.output_tokens
