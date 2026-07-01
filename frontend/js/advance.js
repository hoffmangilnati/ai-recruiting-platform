// Shared polling helper for the continuous-session /advance endpoint (SPEC
// 11, 16): a single call only guarantees one automatic pipeline step runs, so
// callers must poll until the next candidate-facing step is ready (a live
// interview) or the session reaches a terminal status.
import { API_BASE } from "./config.js";

const POLL_INTERVAL_MS = 1500;
const POLL_TIMEOUT_MS = 30000;

export async function pollAdvance(applicationId) {
  const deadline = Date.now() + POLL_TIMEOUT_MS;
  let state = await callAdvance(applicationId);
  while (!isDone(state) && Date.now() < deadline) {
    await sleep(POLL_INTERVAL_MS);
    state = await callAdvance(applicationId);
  }
  return state;
}

function isDone(state) {
  return Boolean(state.interview_id) || state.current_step === "completed";
}

async function callAdvance(applicationId) {
  const res = await fetch(
    `${API_BASE}/api/applications/${encodeURIComponent(applicationId)}/advance`,
    { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }
  );
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
