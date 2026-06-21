"""Loads semantic.yaml and resolves the business terms in a question to their
definitions. The resolved definitions (a) seed the Context tab's semantic block,
(b) are injected into the NL→SQL prompt so the model assembles SQL from controlled
definitions rather than guessing, and (c) render in the Trace tab's "Semantic
resolution" list.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import yaml

_PATH = Path(__file__).resolve().parent / "semantic.yaml"


class SemanticModel:
    def __init__(self, data: dict):
        self.metrics: Dict[str, str] = data.get("metrics", {})
        self.dimensions: List[str] = data.get("dimensions", [])
        self.glossary: List[dict] = data.get("glossary", [])
        self.ranking_triggers: List[str] = data.get("ranking_triggers", [])
        self.ranking_define: str = data.get("ranking_define", "")
        self.join_map: List[dict] = data.get("join_map", [])

    def resolve(self, question: str) -> List[str]:
        q = f" {question.lower().strip()} "
        out: List[str] = []
        for rule in self.glossary:
            if any(k in q for k in rule.get("match", [])):
                d = rule["define"]
                if d not in out:
                    out.append(d)
        if any(t in q for t in self.ranking_triggers) and self.ranking_define not in out:
            out.append(self.ranking_define)
        return out

    def metric_expr(self, name: str) -> Optional[str]:
        return self.metrics.get(name)

    def allowed_dimension(self, name: str) -> bool:
        return name in self.dimensions


# Cache keyed by active version so an in-place edit takes effect on the next turn
# without a restart (a new save → new version id → cache miss → re-parse).
_cache: Dict[int, "SemanticModel"] = {}


def load() -> SemanticModel:
    from store import config_store  # lazy to avoid import-order coupling
    version, text = config_store.get_active_semantic()
    if not text:
        text = _PATH.read_text()  # fallback to the on-disk seed
    if version not in _cache:
        _cache[version] = SemanticModel(yaml.safe_load(text) or {})
    return _cache[version]
