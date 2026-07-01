// Shared polling helper for the continuous-session /advance endpoint (SPEC
// 11, 16): a single call only guarantees one automatic pipeline step runs,
// and a single step can itself take tens of seconds against the real LLM
// engines, so callers must poll (with a bounded per-call timeout and a
// bounded retry on transient failures) until the next candidate-facing step
// is ready (a live interview) or the session reaches a terminal status.
import { API_BASE } from "./config.js";

const POLL_INTERVAL_MS = 1500;
const POLL_TIMEOUT_MS = 60000;
const CALL_TIMEOUT_MS = 45000;
const MAX_CONSECUTIVE_FAILURES = 3;

export async function pollAdvance(applicationId) {
  const deadline = Date.now() + POLL_TIMEOUT_MS;
  let failures = 0;
  let lastState = null;

  while (Date.now() < deadline) {
    try {
      lastState = await callAdvance(applicationId);
      failures = 0;
      if (isDone(lastState)) return lastState;
    } catch (err) {
      failures += 1;
      if (failures >= MAX_CONSECUTIVE_FAILURES) {
        if (lastState) return lastState;
        throw err;
      }
    }
    await sleep(POLL_INTERVAL_MS);
  }

  if (lastState) return lastState;
  throw new Error("advance polling timed out");
}

function isDone(state) {
  return Boolean(state.interview_id) || state.current_step === "completed";
}

async function callAdvance(applicationId) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), CALL_TIMEOUT_MS);
  try {
    const res = await fetch(
      `${API_BASE}/api/applications/${encodeURIComponent(applicationId)}/advance`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
        signal: controller.signal,
      }
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  } finally {
    clearTimeout(timer);
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
