// API base. In dev, Vite proxies "/api" → http://localhost:8000 (see vite.config.js).
// For a tunnel/deploy, override with VITE_API_BASE at build time.
export const API_BASE = import.meta.env.VITE_API_BASE || "/api";
