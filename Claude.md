# Analytics Agent — project guide

## What this is
An enterprise talk-to-data analytics chat. The customer asks questions; the agent
calibrates depth itself and answers, with full transparency into context, evals, and traces.

## The spec lives in /docs
- build-out-plan.md — components, the build order (§4), and the context/memory/eval design.
- final-architecture-and-build-order.md — the 9-layer architecture, DuckDB, the semantic
  layer, the three memory stores, the judge, and the palette tokens.
- eval-library.md — write the actual L1 assertions and L2 judge prompts from this.
- design-reference.jsx — the STATIC UI prototype. Treat it as the visual/UX target:
  build the real, API-connected, DuckDB-backed version to match its layout, tabs,
  components, and palette.

## Stack (locked)
FastAPI + DuckDB backend · React frontend (match design-reference.jsx) ·
Anthropic API (Sonnet for the agent, the most capable model for judges) ·
OpenTelemetry/OpenInference traces · Presidio-style PII masking.

## Rules
- Prefer keeping messaging/rendering code in their own modules; the agent core stays
  framework-agnostic.
- Build in the order in build-out-plan.md §4 — dumb end-to-end first, then add each
  layer when its limit bites. Don't build the vector/graph memory until keyword fails.
- Org reference data is READ-ONLY context; a user query must never write to it.
- Every turn persists one run record (question, context manifest, sql, result, answer,
  depth, assertions, judges, memory delta, trace) — it powers all the tabs.
- Function over polish until the design-reference layout is matched.