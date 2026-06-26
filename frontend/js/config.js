// Backend API base URL (SPEC 12). Candidate screens call the public endpoints.
export const API_BASE = "http://localhost:5000";

// Also expose on window for quick override / debugging in dev.
window.API_BASE = API_BASE;
