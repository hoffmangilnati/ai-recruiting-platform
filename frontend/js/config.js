// Backend API base URL (SPEC 12). Candidate screens call the public endpoints.
// window.__API_BASE__ is injected by env.js (Railway start.sh per-environment;
// empty/missing locally, so this falls back to localhost).
export const API_BASE = window.__API_BASE__ || "http://localhost:5000";

// Also expose on window for quick override / debugging in dev.
window.API_BASE = API_BASE;
