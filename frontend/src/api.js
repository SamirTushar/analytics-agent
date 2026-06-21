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
