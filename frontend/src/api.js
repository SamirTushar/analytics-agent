// Thin client for the backend. The Vite dev server proxies API_BASE ("/api")
// to the FastAPI backend (see vite.config.js).
import { API_BASE } from "./config.js";

async function j(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (_) {}
    throw new Error(`${res.status} ${detail}`);
  }
  return res.json();
}

export async function ask(question, asOf, history) {
  const res = await fetch(`${API_BASE}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, asOf, history }),
  });
  return j(res);
}

export async function getReview() {
  return j(await fetch(`${API_BASE}/review`));
}

export async function putReview(id, verdict, critique) {
  return j(await fetch(`${API_BASE}/review/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ verdict, critique }),
  }));
}

export async function runAlign() {
  return j(await fetch(`${API_BASE}/align`, { method: "POST" }));
}

export async function postFeedback(run_id, signal) {
  return j(await fetch(`${API_BASE}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ run_id, signal }),
  }));
}

// Versioned config (prompt | semantic | judge/<id>) — the V2 control surfaces.
export async function getConfig(asset) {
  return j(await fetch(`${API_BASE}/config/${asset}`));
}

export async function putConfig(asset, content, note) {
  return j(await fetch(`${API_BASE}/config/${asset}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content, note }),
  }));
}

export async function rollbackConfig(asset, version) {
  return j(await fetch(`${API_BASE}/config/${asset}/rollback/${version}`, { method: "POST" }));
}

export async function getEvalsCatalog() {
  return j(await fetch(`${API_BASE}/evals/catalog`));
}

export async function getDisagreements() {
  return j(await fetch(`${API_BASE}/review/disagreements`));
}

export async function getOpsUsage() {
  return j(await fetch(`${API_BASE}/ops/usage`));
}

// Eval Studio (role-gated via X-Role; not real auth — a demo gate).
const roleHdr = (role) => ({ "Content-Type": "application/json", "X-Role": role });

export async function getStudioQueue(role) {
  return j(await fetch(`${API_BASE}/studio/queue`, { headers: roleHdr(role) }));
}
export async function getStudioCandidates(role) {
  return j(await fetch(`${API_BASE}/studio/candidates`, { headers: roleHdr(role) }));
}
export async function getStudioLibrary(role) {
  return j(await fetch(`${API_BASE}/studio/library`, { headers: roleHdr(role) }));
}
export async function studioAnnotate(role, body) {
  return j(await fetch(`${API_BASE}/studio/annotate`, { method: "POST", headers: roleHdr(role), body: JSON.stringify(body) }));
}
export async function studioPromote(role, id) {
  return j(await fetch(`${API_BASE}/studio/promote/${id}`, { method: "POST", headers: roleHdr(role) }));
}
export async function studioRollback(role, id) {
  return j(await fetch(`${API_BASE}/studio/library/${id}/rollback`, { method: "POST", headers: roleHdr(role) }));
}

// Cockpit (logged traces + open-coding)
export async function getTraces(params = {}) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== "")).toString();
  return j(await fetch(`${API_BASE}/traces${qs ? `?${qs}` : ""}`));
}
export async function getTrace(id) {
  return j(await fetch(`${API_BASE}/traces/${id}`));
}
export async function putTraceLabel(id, body) {
  return j(await fetch(`${API_BASE}/traces/${id}/label`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }));
}
export async function getTraceErrorAnalysis() {
  return j(await fetch(`${API_BASE}/traces/error-analysis`));
}
export async function makeEval(id, body) {
  return j(await fetch(`${API_BASE}/traces/${id}/make-eval`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }));
}
